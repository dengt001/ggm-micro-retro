/* retroapp - minimal libretro host for the Game Gear Micro (F1C100s).
 *
 * One host, several cores (compile-time): QuickNES for FC, Genesis Plus GX for MD.
 *
 *   retroapp <rom>                 interactive (built with -DINTERACTIVE=1)
 *   retroapp <rom> --frames N      headless: run N frames, dump <rom>.ppm
 *
 * framebuffer: /dev/fb0 native mode (240x240x32, yres_virtual=480 double page).
 *              The panel mode is NEVER rewritten - forcing 256x238 blacks out
 *              the LCD because the disp driver reprograms the panel timing.
 * input:       /dev/input/event0 (evdev key events)
 * save ram:    <sysdir>/save/<rom>.srm
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <stdint.h>
#include <zlib.h>
#include <unistd.h>
#include <time.h>
#include <fcntl.h>
#include <errno.h>
#include <signal.h>
#include <stdarg.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <linux/fb.h>
#include <linux/input.h>
#include <pthread.h>

#include "libretro.h"
#include "border_data.h"

#ifndef CORE_NAME
#define CORE_NAME "CORE"
#endif
#ifndef CORE_MAX_W
#define CORE_MAX_W 320
#endif
#ifndef CORE_MAX_H
#define CORE_MAX_H 240
#endif

#define FB_W 240
#define FB_H 240

/* ---------- video ---------- */
static uint32_t *g_frame;
static unsigned g_fw, g_fh, g_pitch;
static enum retro_pixel_format g_pixfmt = RETRO_PIXEL_FORMAT_0RGB1555;
/* Fast path for RGB565 cores (PCE, GB, ...): keep the core's surface pointer
 * instead of converting every pixel into g_frame. Valid until next retro_run. */
static const uint16_t *g_src16;
static unsigned g_src16_pitch;      /* in uint16 pixels */
static int g_src16_ok;
static int g_have_frame;
/* g_vid_new is set only when the core delivers real pixels for the current
 * retro_run(). A core-driven frameskip calls back with data=NULL (or delivers
 * no frame at all), so the main loop can avoid re-blitting the old picture. */
static int g_vid_new;
static unsigned long g_vid_frames;   /* real video frames received */
static unsigned long g_vid_null;     /* explicit NULL frameskip callbacks */
static unsigned long g_blit_skip;    /* frontend duplicate blits avoided */
static unsigned long g_aud_und;      /* low-water reports sent to the core */
static int g_scale = 0;      /* 0 = auto fit */
static int g_xoff = -1, g_yoff = -1;

static void video_refresh(const void *data, unsigned width, unsigned height, size_t pitch)
{
	if(!data) { g_vid_null++; return; }
	if(width > CORE_MAX_W || height > CORE_MAX_H) return;  /* never record a size we cannot store */
	g_fw = width;
	g_fh = height;
	g_pitch = (unsigned)pitch;
	if(g_pixfmt == RETRO_PIXEL_FORMAT_RGB565) {
		/* Zero-copy: blit() reads the core's RGB565 surface directly. Saves a
		 * full RGB565 -> XRGB8888 conversion pass on every frame. */
		g_src16 = (const uint16_t *)data;
		g_src16_pitch = (unsigned)(pitch / 2);
		g_src16_ok = 1;
	} else {
		const uint8_t *src = (const uint8_t *)data;
		unsigned y, x;
		g_src16_ok = 0;
		for(y = 0; y < height; y++) {
			const uint8_t *row = src + (size_t)y * pitch;
			uint32_t *dst = g_frame + (size_t)y * CORE_MAX_W;
			if(g_pixfmt == RETRO_PIXEL_FORMAT_XRGB8888) {
				memcpy(dst, row, (size_t)width * 4);
			} else {
				const uint16_t *s = (const uint16_t *)row;
				for(x = 0; x < width; x++) {
					uint16_t c = s[x];
					dst[x] = (uint32_t)(((c >> 10) & 0x1f) << 19 | ((c >> 5) & 0x1f) << 11 | (c & 0x1f) << 3);
				}
			}
		}
	}
	g_have_frame = 1;
	g_vid_frames++;
	g_vid_new = 1;
}

static double now_ms(void);
static void logline(const char *s);
static void logf_(const char *fmt, ...);
static void adump(const char *fmt, ...);
static FILE *g_dg;

/* A core dying silently tells us nothing, and that is exactly what GB/GBC/SMS
 * did on hardware while running fine under qemu (which fixes up unaligned
 * accesses). Record the signal and the faulting address before dying. */
static const char *g_pstage = "start";

static void fatal_sig(int sig, siginfo_t *si, void *uc)
{
	char b[240];
	(void)uc;
	int n = snprintf(b, sizeof(b), "FATAL sig=%d (%s) stage=%s addr=%p code=%d\n",
	                 sig,
	                 sig == SIGBUS ? "SIGBUS" : sig == SIGSEGV ? "SIGSEGV" :
	                 sig == SIGILL ? "SIGILL" : sig == SIGFPE ? "SIGFPE" : "other",
	                 g_pstage, si ? si->si_addr : (void *)0,
	                 si ? si->si_code : -1);
	if(n > 0) { if(write(2, b, (size_t)n) < 0) { /* ignore */ } }
	_exit(128 + sig);
}

static void install_fatal_handlers(void)
{
	struct sigaction sa;
	memset(&sa, 0, sizeof(sa));
	sa.sa_sigaction = fatal_sig;
	sa.sa_flags = SA_NODEFER | SA_SIGINFO;
	sigaction(SIGBUS, &sa, NULL);
	sigaction(SIGSEGV, &sa, NULL);
	sigaction(SIGILL, &sa, NULL);
	sigaction(SIGFPE, &sa, NULL);
}

/* ---------- runtime config ( /retro/retro.cfg ) ----------
 * key=value per line, '#' starts a comment. Missing file or key = default.
 *   audio=1        play sound (0 = skip ALSA entirely)
 *   rate=0         output rate for ALSA; 0 keeps the core's native rate.
 *                  A different rate makes alsa-lib resample, which costs CPU
 *                  on this FPU-less chip, so 0 is normally the fastest.
 *   frameskip=0    draw every (frameskip+1)-th frame
 *   fps=0          pacing target; 0 uses the core's own fps
 */
/* The firmware has no /retro: the tree lives on the nande partition as
 * /mnt/UDISK/system/retro, so the config has to be resolved from the system
 * dir. A hardcoded "/retro/retro.cfg" never opened, which is why audio=0 and
 * every other tunable was silently ignored. */
static char g_sysdir[256] = "/mnt/UDISK/system/retro";

static int cfg_get(const char *key, int def)
{
	char cpath[300];
	FILE *f;
	snprintf(cpath, sizeof(cpath), "%s/retro.cfg", g_sysdir);
	f = fopen(cpath, "r");
	char line[256];
	int val = def;

	if(!f) return def;
	while(fgets(line, sizeof(line), f)) {
		char *p = line, *eq;
		size_t kl;
		while(*p == ' ' || *p == '\t') p++;
		if(*p == '#' || *p == '\n' || !*p) continue;
		eq = strchr(p, '=');
		if(!eq) continue;
		kl = (size_t)(eq - p);
		while(kl && (p[kl - 1] == ' ' || p[kl - 1] == '\t')) kl--;
		if(strlen(key) == kl && !strncmp(p, key, kl)) val = atoi(eq + 1);
	}
	fclose(f);
	return val;
}

/* string variant of cfg_get, used for the button remap table */
static void cfg_str(const char *key, const char *def, char *out, int outn)
{
	char cpath[300], line[256];
	FILE *f;
	size_t kl;

	snprintf(out, (size_t)outn, "%s", def);
	snprintf(cpath, sizeof(cpath), "%s/retro.cfg", g_sysdir);
	f = fopen(cpath, "r");
	if(!f) return;
	while(fgets(line, sizeof(line), f)) {
		char *p = line, *eq, *v;
		while(*p == ' ' || *p == '\t') p++;
		if(*p == '#' || *p == '\n' || !*p) continue;
		eq = strchr(p, '=');
		if(!eq) continue;
		kl = (size_t)(eq - p);
		while(kl && (p[kl - 1] == ' ' || p[kl - 1] == '\t')) kl--;
		if(strlen(key) != kl || strncmp(p, key, kl)) continue;
		v = eq + 1;
		while(*v == ' ' || *v == '\t') v++;
		{
			char *e = v + strlen(v);
			while(e > v && (e[-1] == '\n' || e[-1] == '\r' || e[-1] == ' ' || e[-1] == '\t')) e--;
			*e = 0;
		}
		snprintf(out, (size_t)outn, "%s", v);
	}
	fclose(f);
}

/* ---------- audio (ALSA client API + writer thread) ----------
 * The firmware ships musl-built libasound.so.2 (the stock app uses it) and no
 * OSS /dev/dsp. Hand-rolling the kernel PCM ABI was a dead end - the driver
 * rejected every self-built hw_params - so alsa-lib 1.2.11 is built for
 * arm-linux-musleabi and linked statically (device libc is an old musl without
 * time64 symbols, so a dynamic core binary cannot run there).
 *
 * snd_pcm_writei blocks once the ring is full; doing that from inside
 * retro_run() throttled the core to ~50fps (GB was 117fps before). So the core
 * only appends to a lock-protected ring and a writer thread feeds the PCM. */
typedef struct _snd_pcm snd_pcm_t;

extern int snd_pcm_open(snd_pcm_t **pcm, const char *name, int stream, int mode);
extern int snd_pcm_set_params(snd_pcm_t *pcm, int format, int access, unsigned channels,
                              unsigned rate, int soft_resample, unsigned latency);
extern int snd_pcm_hw_params_any(snd_pcm_t *pcm, void *p);
extern int snd_pcm_hw_params_set_access(snd_pcm_t *pcm, void *p, int access);
extern int snd_pcm_hw_params_set_format(snd_pcm_t *pcm, void *p, int format);
extern int snd_pcm_hw_params_set_channels(snd_pcm_t *pcm, void *p, unsigned ch);
extern int snd_pcm_hw_params_set_rate_near(snd_pcm_t *pcm, void *p, unsigned *rate, int *dir);
extern int snd_pcm_hw_params_set_period_size_near(snd_pcm_t *pcm, void *p, unsigned long *v, int *dir);
extern int snd_pcm_hw_params_set_buffer_size_near(snd_pcm_t *pcm, void *p, unsigned long *v);
extern int snd_pcm_hw_params(snd_pcm_t *pcm, void *p);
extern int snd_pcm_prepare(snd_pcm_t *pcm);

/* software params: without committing a sw_params block the static alsa-lib
 * leaves start_threshold at the default (boundary), so the DMA engine waits
 * for a full boundary-worth of frames before auto-starting. writei() accepts
 * the buffer but never wakes the DMA -> "no error, no sound, buffer never
 * drains". We set a low start_threshold, stop_threshold = buffer, avail_min
 * = one period, exactly like snd_pcm_set_params() does internally. */
extern int snd_pcm_sw_params_current(snd_pcm_t *pcm, void *sw);
extern int snd_pcm_sw_params(snd_pcm_t *pcm, void *sw);
extern int snd_pcm_sw_params_set_start_threshold(snd_pcm_t *pcm, void *sw, unsigned long v);
extern int snd_pcm_sw_params_set_stop_threshold(snd_pcm_t *pcm, void *sw, unsigned long v);
extern int snd_pcm_sw_params_set_avail_min(snd_pcm_t *pcm, void *sw, unsigned long v);

extern long snd_pcm_writei(snd_pcm_t *pcm, const void *buf, unsigned long size);
extern int snd_pcm_recover(snd_pcm_t *pcm, int err, int silent);
extern int snd_pcm_drain(snd_pcm_t *pcm);
extern long snd_pcm_avail_update(snd_pcm_t *pcm);
extern int snd_pcm_delay(snd_pcm_t *pcm, long *delayp);
extern int snd_pcm_close(snd_pcm_t *pcm);
extern const char *snd_strerror(int errnum);

static void amp_enable(void);

#define PCM_PLAYBACK    0
#define PCM_FMT_S16_LE  2
#define PCM_ACC_RW_I    3

static snd_pcm_t *g_pcm;
static unsigned long g_aud_write, g_aud_drop, g_aud_fail;

/* ring: 16384 stereo frames (~370ms at 44.1k) */
#define RING_F      16384u
#define RING_MASK   (RING_F - 1u)
#define AUD_CHUNK   1024u

static int16_t g_ring[RING_F * 2];
static volatile unsigned g_rw, g_rr;          /* free running frame counters */
static pthread_mutex_t g_amx = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t  g_acv = PTHREAD_COND_INITIALIZER;
static pthread_t g_athr;
static volatile int g_arun;
static int16_t g_stage[256 * 2];
static unsigned g_stage_n;
static int cfg_audio = 1, cfg_skip, cfg_rate, cfg_fps, cfg_stretch, cfg_vol = 50;
/* ALSA hw period/buffer in frames; 0 keeps the stock 200/1600. Slow cores with
 * per-frame spikes (PCE ~24-47ms) need a larger buffer to avoid underrun pops. */
static int cfg_aud_per, cfg_aud_buf;
/* Core-driven video frameskip (beetle-pce-fast pce_fast_frameskip):
 * 0 off / 1 auto (underrun-likely) / 2 manual (occupancy threshold). */
static int cfg_core_fskip = 1;
static int cfg_pce_half = 0;      /* PCE: deterministic 1-in-2 rendered frame */
/* Optional explicit LOW watermark in output-rate frames for the TOTAL audible
 * buffer (app ring + queued ALSA frames). 0 derives it from one ALSA period.
 * g_aud_high is the hysteresis release mark. */
static int cfg_aud_under = 0;
static unsigned long g_aud_low, g_aud_high;
static volatile long g_alsa_delay;   /* frames queued in ALSA, writer thread */
static int g_aud_latch;              /* hysteretic underrun request state */
static unsigned long g_aud_min;      /* min total level since last perf line */
#if defined(RETRO_ENVIRONMENT_SET_AUDIO_BUFFER_STATUS_CALLBACK)
static retro_audio_buffer_status_callback_t g_audstat_cb;
#endif

/* ---- software volume driven by the hardware wheel (tp_adc) ----
 * The stock app never opens an ALSA mixer; it reads the resistive wheel via
 * the touch ADC and scales samples itself. Opening the mixer from our process
 * is what kept the BSP codec output powered down (STOCK_NOMIX fixed it), so all
 * volume here is digital gain applied in the writer thread. */
static int cfg_wheel = 1;          /* poll tp_adc wheel */
static int cfg_adc_inv = 0;        /* 1 = ADC value grows as volume decreases */
static int cfg_adc_min = 200;      /* ADC window floor (stock maps from ~200) */
static int cfg_adc_max = 4000;     /* ADC window ceiling (12-bit full scale) */
static int cfg_boost_pct = 500;    /* max digital gain in percent (500=5x) */
static char cfg_adc_path[128] = "/sys/devices/soc/1c24800.tp_adc/value";
static int cfg_wheel_auto = 1;      /* learn min/max from observed travel */
static int cfg_adc_span = 80;       /* min raw span before auto range is valid */
static volatile int g_sw_gain_q8 = 256;  /* target gain, Q8 (256 = unity) */
static pthread_t g_wthr;
static volatile int g_wrun;
static int cfg_xoff = -1, cfg_yoff = -1, cfg_scale = 0;
/* view: "fit" keep aspect fit glass (default), "1:1" pixel-perfect centered.
 * border: "on" draw the DMG/GBC shell bitmap around the 1:1 window, "off" none.
 * border: "on" draw the DMG/GCC shell bitmap around the 1:1 window, "off" none.
 * cfg_cgb mirrors the loaded ROM: true for .gbc, false for plain .gb. */
static int cfg_view_1to1;   /* 1 = 1:1, 0 = fit */
static int cfg_border_on = 1;
static int cfg_cgb;
/* gb colorization: disabled (grayscale) / GBC (default green) / auto
 * (per-title GBC/SGB palette) / internal (built-in internal palette).
 * Native CGB ROMs are colored by the core regardless of this setting. */
static char cfg_palette[16] = "disabled";
static char cfg_view[8] = "fit";
static char cfg_border[8] = "on";
static size_t audio_batch(const int16_t *d, size_t n);
static size_t audio_batch_raw(const int16_t *d, size_t n);

static void *audio_thread(void *arg)
{
	static int16_t buf[AUD_CHUNK * 2];
	(void)arg;
	for(;;) {
		unsigned avail, take, i;
		long rc;

		pthread_mutex_lock(&g_amx);
		while(g_arun && g_rw == g_rr) pthread_cond_wait(&g_acv, &g_amx);
		if(!g_arun) { pthread_mutex_unlock(&g_amx); break; }
		avail = g_rw - g_rr;
		take = avail > AUD_CHUNK ? AUD_CHUNK : avail;
		for(i = 0; i < take; i++) {
			unsigned k = ((g_rr + i) & RING_MASK) * 2;
			buf[i * 2] = g_ring[k];
			buf[i * 2 + 1] = g_ring[k + 1];
		}
		g_rr += take;
		pthread_mutex_unlock(&g_amx);

		/* software volume: smooth toward the wheel target once per chunk to
		 * avoid zipper noise, then scale every S16 sample with clamp. */
		{
			static int cur_gq = 256;
			int tgt = g_sw_gain_q8;
			int d = tgt - cur_gq;
			if(d) {
				int step = d >> 3;
				if(!step) step = d > 0 ? 1 : -1;
				cur_gq += step;
			}
			if(cur_gq != 256) {
				unsigned ns = take * 2u, j;
				for(j = 0; j < ns; j++) {
					int32_t v = ((int32_t)buf[j] * cur_gq) >> 8;
					if(v > 32767) v = 32767;
					else if(v < -32768) v = -32768;
					buf[j] = (int16_t)v;
				}
			}
		}

		rc = snd_pcm_writei(g_pcm, buf, take);
		if(rc < 0) {
			if(snd_pcm_recover(g_pcm, (int)rc, 1) < 0) g_aud_fail++;
			g_alsa_delay = 0;
		} else {
			long dl = 0;
			if((unsigned)rc < take) g_aud_drop += take - (unsigned)rc;
			/* delay = frames still queued in the ALSA buffer (not yet heard).
			 * Only this writer thread touches the PCM handle, so query here. */
			if(snd_pcm_delay(g_pcm, &dl) == 0 && dl >= 0) g_alsa_delay = dl;
		}
	}
	return NULL;
}

/* ---------- hardware volume wheel (touch ADC / PA0 divider) ----------
 * Polls the same sysfs node the stock app reads (fd -> 1c24800.tp_adc/value)
 * and turns it into a software gain. The ADC window/direction are cfg-tunable
 * because the FEL recovery kernel reports a different scale than the normal
 * system; raw values are logged so the range can be calibrated without a
 * rebuild. */
static int wheel_read_raw(void)
{
	FILE *f = fopen(cfg_adc_path, "r");
	char line[64];
	int v = -1;
	if(!f) return -1;
	if(fgets(line, sizeof(line), f)) v = atoi(line);
	fclose(f);
	return v;
}

static void wheel_dump_state(int raw, int lo, int hi, float x, int gq, int ready)
{
	char p[300];
	FILE *f;
	snprintf(p, sizeof(p), "%s/wheel.txt", g_sysdir);
	f = fopen(p, "w");
	if(!f) return;
	fprintf(f, "raw=%d lo=%d hi=%d span=%d ready=%d x=%.3f gq=%d inv=%d "
	           "boost=%d%% auto=%d\n",
	        raw, lo, hi, hi - lo, ready, x, gq, cfg_adc_inv,
	        cfg_boost_pct, cfg_wheel_auto);
	fclose(f);
}

static void *wheel_thread(void *arg)
{
	int flo = cfg_adc_min, fhi = cfg_adc_max;
	int bad_logged = 0, tick = 0;
	int seen = 0, lo = 0, hi = 0;
	float maxg = cfg_boost_pct / 100.0f;
	(void)arg;
	if(fhi < flo) { int t = flo; flo = fhi; fhi = t; }

	logf_("wheel: start path=%s auto=%d fixed=%d..%d span=%d inv=%d boost=%d%%",
	      cfg_adc_path, cfg_wheel_auto, flo, fhi, cfg_adc_span,
	      cfg_adc_inv, cfg_boost_pct);

	while(g_wrun) {
		int raw = wheel_read_raw();
		if(raw < 0) {
			if(!bad_logged) {
				logf_("wheel: cannot read %s (wheel disabled)", cfg_adc_path);
				bad_logged = 1;
			}
			break;
		}

		if(cfg_wheel_auto) {
			/* Learn the endpoints from the user's actual travel this session.
			 * The FEL/recovery kernel reports a different ADC scale, so a fixed
			 * 12-bit window cannot be trusted; min/max converge as the wheel is
			 * turned. First sample seeds both ends. */
			if(!seen) { lo = hi = raw; seen = 1; }
			else { if(raw < lo) lo = raw; if(raw > hi) hi = raw; }
		} else {
			lo = flo; hi = fhi;
		}

		{
			int span = hi - lo;
			int ready = (span > 0) &&
			            (!cfg_wheel_auto || span >= cfg_adc_span);
			float x;
			int gq;
			if(ready) {
				x = (float)(raw - lo) / (float)span;
				if(x < 0) x = 0; else if(x > 1) x = 1;
				if(cfg_adc_inv) x = 1.0f - x;
				/* Linear mapping, matching the stock app. */
				gq = (int)(256.0f * maxg * x);
				if(gq < 0) gq = 0;
			} else {
				/* Not turned far enough to calibrate yet: a conservative fixed
				 * level instead of silence or a division by a tiny span. */
				x = -1.0f;
				gq = (int)(256.0f * maxg * 0.5f);
			}
			g_sw_gain_q8 = gq;
			if((tick++ % 8) == 0) {
				logf_("wheel: raw=%d win=%d..%d ready=%d x=%.2f gq=%d",
				      raw, lo, hi, ready, x, gq);
				wheel_dump_state(raw, lo, hi, x, gq, ready);
			}
		}
		usleep(120000);
	}
	return NULL;
}

static void wheel_start(void)
{
	g_wrun = 1;
	if(pthread_create(&g_wthr, NULL, wheel_thread, NULL) != 0) {
		g_wrun = 0;
		logf_("wheel: thread create failed");
	}
}

static void wheel_stop(void)
{
	if(g_wrun) {
		g_wrun = 0;
		pthread_join(g_wthr, NULL);
	}
}

/* ---------- mixer (volume + amp switches) ----------
 * On this hardware the DAC gain control "dac digital volume" comes up at 0,
 * which is silence even though the PCM stream is fine. Turn every playback
 * volume up and close every amp/mute switch on open. */
typedef struct _snd_mixer snd_mixer_t;
typedef struct _snd_mixer_elem snd_mixer_elem_t;
typedef struct _snd_mixer_selem_id snd_mixer_selem_id_t;

extern int snd_mixer_open(snd_mixer_t **mixer, int mode);
extern int snd_mixer_attach(snd_mixer_t *mixer, const char *name);
extern int snd_mixer_selem_register(snd_mixer_t *mixer, void *options, void **classp);
extern int snd_mixer_load(snd_mixer_t *mixer);
extern void snd_mixer_free(snd_mixer_t *mixer);
extern int snd_mixer_close(snd_mixer_t *mixer);
extern snd_mixer_elem_t *snd_mixer_first_elem(snd_mixer_t *mixer);
extern snd_mixer_elem_t *snd_mixer_elem_next(snd_mixer_elem_t *elem);
extern int snd_mixer_elem_get_type(snd_mixer_elem_t *elem);
extern void snd_mixer_selem_get_id(snd_mixer_elem_t *element, snd_mixer_selem_id_t *id);
extern int snd_mixer_selem_id_malloc(snd_mixer_selem_id_t **ptr);
extern void snd_mixer_selem_id_free(snd_mixer_selem_id_t *obj);
extern const char *snd_mixer_selem_id_get_name(const snd_mixer_selem_id_t *obj);
extern int snd_mixer_selem_has_playback_volume(snd_mixer_elem_t *elem);
extern int snd_mixer_selem_has_playback_switch(snd_mixer_elem_t *elem);
extern int snd_mixer_selem_get_playback_volume_range(snd_mixer_elem_t *elem, long *lo, long *hi);
extern int snd_mixer_selem_get_playback_volume(snd_mixer_elem_t *elem, int ch, long *v);
extern int snd_mixer_selem_set_playback_volume_all(snd_mixer_elem_t *elem, long v);
extern int snd_mixer_selem_get_playback_switch(snd_mixer_elem_t *elem, int ch, int *v);
extern int snd_mixer_selem_set_playback_switch_all(snd_mixer_elem_t *elem, int v);

/* ---------- mixer (named and explicit) ----------
 * This vendor codec bakes the polarity into the control name:
 *   "dac: left mute", "dac: left mixer mute: left dac", ...
 *                    1 = muted (no audio), 0 = passes audio
 *   "dac: left chanel en", "External Speaker", "head phone power", "... en"
 *                    1 = on, 0 = off
 * The first version drove every playback switch to 1. That did power the
 * amplifiers, but it also put every "mute" control to 1, so the PCM stream
 * stayed perfect and the speaker stayed silent. Now mutes go to 0 and enables
 * to 1, by name, and every change lands in the log. */
#define AUD_ROUTE_HP   0
#define AUD_ROUTE_SPK  1
#define AUD_ROUTE_BOTH 2

static snd_mixer_t *g_mx;
static unsigned g_audrate = 44100;
static unsigned g_outrate = 48000;
static int g_cardidx = -1;
static char g_cardname[64] = "none";
static int16_t rs_prev[2], rs_cur[2];
static uint64_t rs_acc;

/* snd_mixer_selem_get_id() fills a caller-owned id: passing the element alone
 * (as the first attempt did) leaves the id pointer uninitialised and
 * alsa-lib aborts on its own assertion. One id buffer is enough, it is only
 * used for name lookup. */
static snd_mixer_selem_id_t *g_mxid;

static const char *mx_name(snd_mixer_elem_t *e)
{
	if(!g_mxid || !e) return NULL;
	snd_mixer_selem_get_id(e, g_mxid);
	return snd_mixer_selem_id_get_name(g_mxid);
}

static snd_mixer_elem_t *mx_find(const char *name)
{
	snd_mixer_elem_t *e;

	if(!g_mx) return NULL;
	for(e = snd_mixer_first_elem(g_mx); e; e = snd_mixer_elem_next(e)) {
		const char *n = mx_name(e);
		if(n && !strcmp(n, name)) return e;
	}
	return NULL;
}

static int mx_sw(const char *name, int val)
{
	snd_mixer_elem_t *e = mx_find(name);
	int cur = -1;

	if(!e || !snd_mixer_selem_has_playback_switch(e)) {
		logf_("mixer: sw '%s' not found, want %d", name, val);
		return 0;
	}
	snd_mixer_selem_get_playback_switch(e, 0, &cur);
	if(cur != val) snd_mixer_selem_set_playback_switch_all(e, val);
	logf_("mixer: sw '%s' %d -> %d", name, cur, val);
	return 1;
}

static int mx_sw2(const char *a, const char *b, int val)
{
	if(mx_find(a)) return mx_sw(a, val);
	if(b && mx_find(b)) return mx_sw(b, val);
	logf_("mixer: sw '%s' not found, want %d", a, val);
	return 0;
}

static int mx_vol(const char *name, long val)
{
	snd_mixer_elem_t *e = mx_find(name);
	long lo = 0, hi = 0, cur = -1;

	if(!e || !snd_mixer_selem_has_playback_volume(e)) {
		logf_("mixer: vol '%s' not found, want %ld", name, val);
		return 0;
	}
	snd_mixer_selem_get_playback_volume_range(e, &lo, &hi);
	if(val < lo) val = lo;
	if(val > hi) val = hi;
	snd_mixer_selem_get_playback_volume(e, 0, &cur);
	if(cur != val) snd_mixer_selem_set_playback_volume_all(e, val);
	logf_("mixer: vol '%s' %ld -> %ld (range %ld..%ld)", name, cur, val, lo, hi);
	return 1;
}

/* The DAC feeds its own output mixer; the speaker leg is fed from that same
 * mixer, the headphone leg straight from the DAC. Which leg actually reaches
 * the tiny loudspeaker is board specific, so both can be driven at once and
 * the first boot picks the audible one. */
static void audio_route(int mode)
{
	int hp = (mode != AUD_ROUTE_SPK);
	int spk = (mode != AUD_ROUTE_HP);

	mx_sw2("dac: left chanel en", "dac: left chanle en", 1);
	mx_sw("dac: right chanel en", 1);
	mx_sw("dac: left analog output mixer en", 1);
	mx_sw("dac: right analog output mixer en", 1);
	mx_sw("head phone power", hp ? 1 : 0);
	mx_sw("External Speaker", spk ? 1 : 0);
	mx_sw("SPK_L Mux Left Mixer en", spk ? 1 : 0);
	mx_sw("SPK_R Mux Right Mixer en", spk ? 1 : 0);
}


static int mix_open(void)
{
	snd_mixer_t *mx = NULL;
	int rc;
	if((rc = snd_mixer_open(&mx, 0)) < 0) { logf_("mixer: open failed rc=%d", rc); return -1; }
	if((rc = snd_mixer_attach(mx, "hw:0")) < 0) { logf_("mixer: attach failed rc=%d", rc); snd_mixer_close(mx); return -1; }
	snd_mixer_selem_register(mx, NULL, NULL);
	if((rc = snd_mixer_load(mx)) < 0) logf_("mixer: load rc=%d", rc);
	g_mx = mx;
	if(!g_mxid && snd_mixer_selem_id_malloc(&g_mxid) < 0) g_mxid = NULL;
	return 0;
}

/* Route matched to a known-good F1C100s (sun3iw1) internal-codec playback
 * setup: both DACs feed the output mixer, overall DAC mute off, HP straight
 * from the DAC, no leg cross-feed, volumes at max.
 *
 * Naming polarity on this vendor driver: the per-source "mixer mute: X"
 * switches are source-connect switches - On(1) means that source is added to
 * the output mixer (the word "mute" in the name is misleading). Only the
 * plain "dac: left/right mute" is a real DAC mute (0 = unmuted). */
static void mix_route_good(void)
{
	/* DAC channels enabled */
	mx_sw2("dac: left chanel en", "dac: left chanle en", 1);
	mx_sw("dac: right chanel en", 1);
	/* DAC -> output mixer enables */
	mx_sw("dac: left analog output mixer en", 1);
	mx_sw("dac: right analog output mixer en", 1);
	/* real DAC mute: off */
	mx_sw("dac: left mute", 0);
	mx_sw("dac: right mute", 0);
	/* connect both DACs into each output mixer */
	mx_sw("dac: left mixer mute: left dac", 1);
	mx_sw("dac: left mixer mute: right dac", 1);
	mx_sw("dac: right mixer mute: left dac", 1);
	mx_sw("dac: right mixer mute: right dac", 1);
	/* keep other analog sources out of the playback mixer */
	mx_sw("dac: left mixer mute: FM", 0);
	mx_sw("dac: left mixer mute: linein", 0);
	mx_sw("dac: left mixer mute: mic", 0);
	mx_sw("dac: right mixer mute: FM", 0);
	mx_sw("dac: right mixer mute: linein", 0);
	mx_sw("dac: right mixer mute: mic", 0);
	/* no cross-feed between the two HP legs */
	mx_sw("dac: left hpout to right hpout", 0);
	mx_sw("dac: right hpout to left hpout", 0);
	/* HP leg straight from the DAC */
	mx_sw("hp left source select: 0-dac, 1-mixer", 0);
	mx_sw("hp right source select: 0-dac, 1-mixer", 0);
	mx_sw("head phone power", 1);
	mx_sw("Headphone", 1);
	/* speaker leg, best effort on this board variant */
	mx_sw("External Speaker", 1);
	mx_sw("SPK_L Mux Left Mixer en", 1);
	mx_sw("SPK_R Mux Right Mixer en", 1);
	mx_vol("dac digital volume", 63);
	mx_vol("head phone volume", 63);
}

static void mix_dump(const char *tag)
{
	snd_mixer_t *mx = NULL;
	snd_mixer_elem_t *e;
	if(snd_mixer_open(&mx, 0) < 0) { adump("dump: open fail"); return; }
	if(snd_mixer_attach(mx, "hw:0") < 0) { adump("dump: attach fail"); snd_mixer_close(mx); return; }
	snd_mixer_selem_register(mx, NULL, NULL);
	snd_mixer_load(mx);
	if(!g_mxid && snd_mixer_selem_id_malloc(&g_mxid) < 0) g_mxid = NULL;
	adump("=== mixer %s ===", tag);
	for(e = snd_mixer_first_elem(mx); e; e = snd_mixer_elem_next(e)) {
		char line[220]; int o=0;
		const char *n; int sw=-1; long v=0,lo=0,hi=0;
		snd_mixer_selem_get_id(e, g_mxid);
		n = snd_mixer_selem_id_get_name(g_mxid);
		o += snprintf(line+o, sizeof(line)-o, "%-40s", n?n:"?");
		if(snd_mixer_selem_has_playback_switch(e)) {
			snd_mixer_selem_get_playback_switch(e, 0, &sw);
			o += snprintf(line+o, sizeof(line)-o, " sw=%d", sw);
		}
		if(snd_mixer_selem_has_playback_volume(e)) {
			snd_mixer_selem_get_playback_volume_range(e, &lo, &hi);
			snd_mixer_selem_get_playback_volume(e, 0, &v);
			o += snprintf(line+o, sizeof(line)-o, " vol=%ld[%ld..%ld]", v, lo, hi);
		}
		adump("%s", line);
	}
	snd_mixer_close(mx);
}

/* The stock app never opens the mixer at all: it only opens the PCM and the
 * codec's boot-default DAPM route already reaches the speaker. Our previous
 * full mix_route_good() rewrote every playback switch, and although the PCM
 * stream and writei were perfect (fails=0, rms non-zero) the speaker stayed
 * silent - one of those route/mux changes killed the output leg. So now: open
 * the mixer, leave every switch exactly as the codec defaulted them, and only
 * make sure the two DAC/headphone volume sliders are not sitting at 0. */
static void audio_mixer_init(void)
{

	if(mix_open() < 0) return;

	mx_vol("dac digital volume", 63);
	mx_vol("head phone volume", 63);
	snd_mixer_handle_events(g_mx);
	logf_("mixer: default route kept, volumes raised only");
}

/* Stock-identical manual hw_params: open with NO_AUTO_RESAMPLE|NO_SOFTVOL,
 * S16_LE, interleaved, stereo, period 200 / buffer 1600. The old sunxi codec
 * driver does not reliably honour the generic snd_pcm_set_params() defaults
 * (plug/softvol layer + latency-derived period), so mirror the firmware app. */
static snd_pcm_t *open_stock_pcm(const char *dev, unsigned want, unsigned *got_rate)
{
	snd_pcm_t *pcm = NULL;
	unsigned char hwbuf[1024] __attribute__((aligned(16)));
	void *hw = hwbuf;
	unsigned rate = want;
	unsigned long per = cfg_aud_per > 0 ? (unsigned long)cfg_aud_per : 200;
	unsigned long buf = cfg_aud_buf > 0 ? (unsigned long)cfg_aud_buf : 1600;
	int dir = 0, rc;

	rc = snd_pcm_open(&pcm, dev, PCM_PLAYBACK, 0x90000);
	if(rc < 0) { logf_("audio: open %s rc=%d", dev, rc); return NULL; }
	memset(hwbuf, 0, sizeof(hwbuf));
	if((rc = snd_pcm_hw_params_any(pcm, hw)) < 0) { logf_("audio: any %s rc=%d", dev, rc); goto bad; }
	if((rc = snd_pcm_hw_params_set_access(pcm, hw, PCM_ACC_RW_I)) < 0) { logf_("audio: acc rc=%d", rc); goto bad; }
	if((rc = snd_pcm_hw_params_set_format(pcm, hw, PCM_FMT_S16_LE)) < 0) { logf_("audio: fmt rc=%d", rc); goto bad; }
	if((rc = snd_pcm_hw_params_set_channels(pcm, hw, 2)) < 0) { logf_("audio: ch rc=%d", rc); goto bad; }
	if((rc = snd_pcm_hw_params_set_rate_near(pcm, hw, &rate, &dir)) < 0) { logf_("audio: rate rc=%d", rc); goto bad; }
	if((rc = snd_pcm_hw_params_set_period_size_near(pcm, hw, &per, &dir)) < 0) { logf_("audio: per rc=%d", rc); goto bad; }
	if((rc = snd_pcm_hw_params_set_buffer_size_near(pcm, hw, &buf)) < 0) { logf_("audio: buf rc=%d", rc); goto bad; }
	if((rc = snd_pcm_hw_params(pcm, hw)) < 0) { logf_("audio: hw_params rc=%d", rc); goto bad; }

#ifndef STOCK_ALIGN
	/* commit software params: low start threshold so the DMA starts on the
	 * first chunk, stop_threshold at the buffer, avail_min one period. The
	 * plain hw_params path does not set these otherwise. */
	{
		unsigned char swbuf[512] __attribute__((aligned(16)));
		void *sw = swbuf;
		unsigned long per_sw = per, buf_sw = buf;
		if((rc = snd_pcm_sw_params_current(pcm, sw)) < 0) { logf_("audio: sw_current rc=%d", rc); goto bad; }
		snd_pcm_sw_params_set_start_threshold(pcm, sw, per_sw);
		snd_pcm_sw_params_set_stop_threshold(pcm, sw, buf_sw);
		snd_pcm_sw_params_set_avail_min(pcm, sw, per_sw);
		if((rc = snd_pcm_sw_params(pcm, sw)) < 0) { logf_("audio: sw_params rc=%d", rc); goto bad; }
	}
	/* explicit prepare: sw_params commit leaves the stream PREPARED; some old
	 * vendor codec drivers only arm the DMA on an explicit prepare. */
	snd_pcm_prepare(pcm);
#endif

	if(got_rate) *got_rate = rate;
	logf_("audio: %s ok rate=%u per=%lu buf=%lu", dev, rate, per, buf);
	return pcm;
bad:
	snd_pcm_close(pcm);
	return NULL;
}

static void audio_open(unsigned core_rate)
{
#ifndef STOCK_ALIGN
	amp_enable();
#endif
	static const char *devs[5];
	char d0[32], d1[32];
	static const unsigned rates[] = { 48000, 44100, 32000, 22050, 0 };
	unsigned want;
	int di, ri;

	g_audrate = core_rate ? core_rate : 44100;
#ifdef STOCK_ALIGN
	/* stock app opens only "default"; do not probe hw:/plughw first. */
	devs[0] = "default";
	devs[1] = NULL;
#else
	snprintf(d0, sizeof(d0), "hw:%d,0", g_cardidx >= 0 ? g_cardidx : 0);
	snprintf(d1, sizeof(d1), "hw:%d,0", g_cardidx == 0 ? 1 : 0);
	devs[0] = d0;
	devs[1] = d1;
	devs[2] = "default";
	devs[3] = "plughw:0,0";
	devs[4] = NULL;
#endif
	g_outrate = 0;
	for(di = 0; devs[di] && !g_pcm; di++) {
		for(ri = 0; rates[ri]; ri++) {
			unsigned got = 0;

			want = cfg_rate > 0 ? (unsigned)cfg_rate : rates[ri];
			g_pcm = open_stock_pcm(devs[di], want, &got);
			if(g_pcm) { g_outrate = got ? got : want; break; }
		}
	}
	if(!g_pcm || !g_outrate) { logf_("audio: no working device"); g_pcm = NULL; return; }
	g_audrate = core_rate ? core_rate : g_outrate;
	g_rw = g_rr = 0;
	g_stage_n = 0;
	rs_acc = 0;
	rs_prev[0] = rs_prev[1] = rs_cur[0] = rs_cur[1] = 0;
	g_alsa_delay = 0;
	g_aud_latch = 0;
	g_aud_min = ~0UL;
	g_arun = 1;
	if(pthread_create(&g_athr, NULL, audio_thread, NULL) != 0) {
		logf_("audio: thread failed, writing inline");
		g_arun = 0;
	}
#if defined(STOCK_NOMIX)
	/* v2 stock path: never open the mixer at all. The stock firmware app
	 * only opens the PCM device and leaves codec power/routing at kernel
	 * defaults; opening a mixer control element from a second client was
	 * the last untested app-side variable (NOMIX env cannot be passed
	 * because the boot wrapper execs us with envp=NULL). */
	logf_("audio: mixer init compiled out (STOCK_NOMIX)");
#else
	if(!getenv("NOMIX")) audio_mixer_init();
	else logf_("audio: mixer init skipped (NOMIX)");
#endif
	if(cfg_wheel) wheel_start();
}

static void beep(unsigned hz, int ms)
{
	static int16_t buf[256 * 2];
	unsigned rate = g_audrate ? g_audrate : 44100;
	uint64_t phase = 0, step = ((uint64_t)hz << 32) / rate;
	int total = (int)((uint64_t)rate * (unsigned)ms / 1000), done = 0;

	if(!g_pcm) return;
	while(done < total) {
		int n = total - done > 256 ? 256 : total - done, i;
		for(i = 0; i < n; i++) {
			phase += step;
			buf[i * 2] = buf[i * 2 + 1] = (phase & 0x80000000ull) ? 12000 : -12000;
		}
		(void)audio_batch(buf, (size_t)n);
		usleep((unsigned)((uint64_t)n * 1000000ull / rate));
		done += n;
	}
}

static int pick_card(void)
{
	FILE *f = fopen("/proc/asound/cards", "r");
	char line[256];
	int best = -1, bestscore = 99;

	if(!f) { adump("cards: <missing>"); g_cardidx = 0; return 0; }
	while(fgets(line, sizeof(line), f)) {
		int idx;
		char nm[64];

		nm[0] = 0;
		if(sscanf(line, " %d [ %63[^]] ]", &idx, nm) == 2) {
			int sc = 5;
			size_t n = strlen(nm);
			while(n && nm[n - 1] == ' ') nm[--n] = 0;
			if(strstr(nm, "nau")) sc = 0;
			else if(strstr(nm, "daudio")) sc = 1;
			else if(strstr(nm, "codec")) sc = 2;
			adump("card %d = '%s' score=%d", idx, nm, sc);
			if(sc < bestscore) { bestscore = sc; best = idx; snprintf(g_cardname, sizeof(g_cardname), "%s", nm); }
		}
	}
	fclose(f);
	if(best < 0) { best = 0; snprintf(g_cardname, sizeof(g_cardname), "fallback"); }
	g_cardidx = best;
	adump("card pick = %d '%s'", g_cardidx, g_cardname);
	return g_cardidx;
}

static void adump(const char *fmt, ...)
{
	char b[1024];
	va_list ap;

	if(!g_dg) return;
	va_start(ap, fmt);
	vsnprintf(b, sizeof(b), fmt, ap);
	va_end(ap);
	fprintf(g_dg, "%s\n", b);
	fflush(g_dg);
}

static void dump_file2(const char *path)
{
	char line[512];
	FILE *f = fopen(path, "r");

	if(!f) { adump("%s <missing>", path); return; }
	while(fgets(line, sizeof(line), f)) {
		size_t n = strlen(line);
		while(n && (line[n - 1] == '\n' || line[n - 1] == '\r')) line[--n] = 0;
		if(n) adump("%s: %s", path, line);
	}
	fclose(f);
}

static void dump_codec_regs(const char *tag)
{
	static const unsigned long base = 0x01c23c00ul;
	const unsigned long page = 0x1000;
	unsigned long pbase = base & ~(page - 1);
	unsigned off = (unsigned)(base - pbase);
	int fd = open("/dev/mem", O_RDONLY | O_SYNC);
	volatile unsigned char *m;
	int i;

	if(fd < 0) { adump("regs %s: /dev/mem open failed errno=%d", tag, errno); return; }
	m = mmap(NULL, page, PROT_READ, MAP_SHARED, fd, (off_t)pbase);
	if(m == MAP_FAILED) { adump("regs %s: mmap failed errno=%d", tag, errno); close(fd); return; }
	for(i = 0; i < 0x9c; i += 32) {
		int j, lim = i + 32;
		char line[512];
		int n = 0;

		if(lim > 0x9c) lim = 0x9c;
		for(j = i; j < lim; j += 4) {
			unsigned v = 0;
			memcpy(&v, (const void *)(m + off + j), 4);
			n += snprintf(line + n, sizeof(line) - (size_t)n, "%02x=%08x ", j, v);
		}
		adump("regs %s: %s", tag, line);
	}
	munmap((void *)m, page);
	close(fd);
}

static void tone_write(snd_pcm_t *pcm, unsigned rate, unsigned hz, int ms)
{
	static int16_t buf[512 * 2];
	uint64_t phase = 0, step = ((uint64_t)hz << 32) / (rate ? rate : 44100);
	int total = (int)((uint64_t)(rate ? rate : 44100) * (unsigned)ms / 1000), done = 0;

	if(!pcm) return;
	while(done < total) {
		int n = total - done > 512 ? 512 : total - done, i;
		for(i = 0; i < n; i++) {
			phase += step;
			buf[i * 2] = buf[i * 2 + 1] = (phase & 0x80000000ull) ? 30000 : -30000;
		}
		if(snd_pcm_writei(pcm, buf, (unsigned long)n) < 0) break;
		done += n;
	}
}

static void play_tone(snd_pcm_t *pcm, unsigned rate, unsigned hz, int ms)
{
	tone_write(pcm, rate, hz, ms);
	snd_pcm_drain(pcm);
}

static snd_pcm_t *pcm_open_stock_r(const char *dev, unsigned want);

/* one sustained playback session; capture DAPM state + regs + mixer mid-stream */
static void cli_rate_session(unsigned rate, const char *tag)
{
	snd_pcm_t *pcm = pcm_open_stock_r("default", rate);
	int k;

	if(!pcm) { adump("%s: open failed rate=%u", tag, rate); return; }
	adump("%s: sustained 1kHz @%u", tag, rate);
	for(k = 0; k < 12; k++) {
		tone_write(pcm, rate, 1000, 200);
		if(k == 5) {
			dump_file2("/sys/kernel/debug/asoc/audiocodec/1c23c00.codec/dapm/Playback");
			dump_codec_regs(tag);
			if(g_mx) mix_dump(tag);
		}
		usleep(180000);
	}
	snd_pcm_drain(pcm);
	snd_pcm_close(pcm);
}

static snd_pcm_t *pcm_open_rate(const char *dev, unsigned rate)
{
	snd_pcm_t *pcm = NULL;
	int rc;

	if(snd_pcm_open(&pcm, dev, PCM_PLAYBACK, 0) < 0) { adump("open %s failed", dev); return NULL; }
	rc = snd_pcm_set_params(pcm, PCM_FMT_S16_LE, PCM_ACC_RW_I, 2, rate, 1, 120000);
	if(rc < 0) { adump("params %s %u failed rc=%d", dev, rate, rc); snd_pcm_close(pcm); return NULL; }
	return pcm;
}

/* ---- stock-identical PCM setup: "default", 48k, S16, 2ch, period 200, buffer 1600 ---- */
static snd_pcm_t *pcm_open_stock_r(const char *dev, unsigned want)
{
	snd_pcm_t *pcm = NULL;
	unsigned char hwbuf[1024] __attribute__((aligned(16)));
	void *hw = hwbuf;
	unsigned rate = want ? want : 48000;
	unsigned long per = 200, buf = 1600;
	int dir = 0, rc;

	rc = snd_pcm_open(&pcm, dev, PCM_PLAYBACK, 0x90000);
	if(rc < 0) { adump("stk: open %s rc=%d", dev, rc); return NULL; }
	memset(hwbuf, 0, sizeof(hwbuf));
	if((rc = snd_pcm_hw_params_any(pcm, hw)) < 0) { adump("stk: any rc=%d", rc); goto bad; }
	if((rc = snd_pcm_hw_params_set_access(pcm, hw, PCM_ACC_RW_I)) < 0) { adump("stk: acc rc=%d", rc); goto bad; }
	if((rc = snd_pcm_hw_params_set_format(pcm, hw, PCM_FMT_S16_LE)) < 0) { adump("stk: fmt rc=%d", rc); goto bad; }
	if((rc = snd_pcm_hw_params_set_channels(pcm, hw, 2)) < 0) { adump("stk: ch rc=%d", rc); goto bad; }
	if((rc = snd_pcm_hw_params_set_rate_near(pcm, hw, &rate, &dir)) < 0) { adump("stk: rate rc=%d", rc); goto bad; }
	if((rc = snd_pcm_hw_params_set_period_size_near(pcm, hw, &per, &dir)) < 0) { adump("stk: per rc=%d", rc); goto bad; }
	if((rc = snd_pcm_hw_params_set_buffer_size_near(pcm, hw, &buf)) < 0) { adump("stk: buf rc=%d", rc); goto bad; }
	if((rc = snd_pcm_hw_params(pcm, hw)) < 0) { adump("stk: params rc=%d", rc); goto bad; }
	{
		unsigned char swbuf[512] __attribute__((aligned(16)));
		void *sw = swbuf;
		if(snd_pcm_sw_params_current(pcm, sw) < 0) { adump("stk: sw_current failed"); goto bad; }
		snd_pcm_sw_params_set_start_threshold(pcm, sw, per);
		snd_pcm_sw_params_set_stop_threshold(pcm, sw, buf);
		snd_pcm_sw_params_set_avail_min(pcm, sw, per);
		if((rc = snd_pcm_sw_params(pcm, sw)) < 0) { adump("stk: sw_params rc=%d", rc); goto bad; }
		snd_pcm_prepare(pcm);
	}
	adump("stk: ok dev=%s rate=%u per=%lu buf=%lu", dev, rate, per, buf);
	return pcm;
bad:
	snd_pcm_close(pcm);
	return NULL;
}

/* rhythmic 1kHz beeps, impossible to miss */
static void tone_rhythm(snd_pcm_t *pcm, unsigned rate, unsigned hz)
{
	int k;
	for(k = 0; k < 6; k++) {
		play_tone(pcm, rate, hz, 700);
		usleep(400000);
	}
}

static void audio_sweep(void)
{
	char p[300];
	FILE *f;
	snd_pcm_t *pcm;
	int k;

	snprintf(p, sizeof(p), "%s/audio_diag", g_sysdir);
	f = fopen(p, "r");
	if(!f) return;
	fclose(f);
	snprintf(p, sizeof(p), "%s/audio_diag.txt", g_sysdir);
	g_dg = fopen(p, "w");
	if(!g_dg) return;

	adump("RATE44 start");
	dump_file2("/proc/asound/cards");
	pick_card();
	dump_codec_regs("idle");
	pcm = pcm_open_stock_r("hw:0,0", 44100);
	if(!pcm) { adump("44: open failed"); fclose(g_dg); g_dg = NULL; return; }
	dump_codec_regs("params44");
	for(k = 0; k < 3; k++) {
		adump("44: tone 1kHz 4s  #%d", k);
		dump_codec_regs("pre-tone");
		play_tone(pcm, 44100, 1000, 4000);
		dump_codec_regs("post-tone");
		adump("44: silence 3s #%d", k);
		sleep(3);
	}
	snd_pcm_close(pcm);
	adump("RATE44 done");
	fclose(g_dg);
	g_dg = NULL;
}

static void audio_ping(void)
{
	char p[300];
	FILE *f;

	snprintf(p, sizeof(p), "%s/audio_diag", g_sysdir);
	f = fopen(p, "r");
	if(!f) return;
	fclose(f);
	logf_("ping: core=%u out=%u", g_audrate, g_outrate);
	beep(440, 1200);
	unlink(p);
}

static void audio_close(void)
{
	if(!g_pcm) return;
	if(g_stage_n) { size_t n = g_stage_n; g_stage_n = 0; (void)audio_batch(g_stage, n); }
	if(g_arun) {
		pthread_mutex_lock(&g_amx);
		g_arun = 0;
		pthread_cond_signal(&g_acv);
		pthread_mutex_unlock(&g_amx);
		pthread_join(g_athr, NULL);
		/* let the driver finish what is already queued */
		{
			long p;
			int guard = 0;
			while((p = (long)snd_pcm_avail_update(g_pcm)) > 0 && guard++ < 200) usleep(5000);
		}
	}
	wheel_stop();
	snd_pcm_drain(g_pcm);
	snd_pcm_close(g_pcm);
	g_pcm = NULL;
	if(g_mx) { snd_mixer_close(g_mx); g_mx = NULL; }
	logf_("audio: close writes=%lu drops=%lu fails=%lu", g_aud_write, g_aud_drop, g_aud_fail);
}

/* linear resampler: core rate -> hardware rate (state kept across blocks) */
static size_t rs_convert(const int16_t *in, size_t n, int16_t *out, size_t cap)
{
	uint64_t step;
	size_t i = 0, o = 0;

	if(!g_outrate || g_audrate == g_outrate) {
		if(n > cap) n = cap;
		memcpy(out, in, n * 2 * sizeof(int16_t));
		return n;
	}
	step = ((uint64_t)g_audrate << 32) / (uint64_t)g_outrate;
	while(o < cap && i < n) {
		while(rs_acc >= (1ull << 32) && i < n) {
			rs_acc -= (1ull << 32);
			rs_prev[0] = rs_cur[0];
			rs_prev[1] = rs_cur[1];
			rs_cur[0] = in[i * 2];
			rs_cur[1] = in[i * 2 + 1];
			i++;
		}
		if(rs_acc >= (1ull << 32)) break;
		{
			int32_t f = (int32_t)(rs_acc >> 16);
			int32_t a = rs_prev[0], bb = rs_cur[0];
			int32_t c = rs_prev[1], dd = rs_cur[1];
			out[o * 2]     = (int16_t)(a + (((bb - a) * f) >> 16));
			out[o * 2 + 1] = (int16_t)(c + (((dd - c) * f) >> 16));
			o++;
			rs_acc += step;
		}
	}
	return o;
}

static size_t audio_batch(const int16_t *d, size_t n)
{
	int16_t rsbuf[1024 * 2];
	size_t k;

	if(!g_pcm || !d || !n) return n;
	if(g_outrate && g_audrate != g_outrate) {
		size_t off = 0;
		while(off < n) {
			size_t chunk = n - off > 512 ? 512 : n - off;
			k = rs_convert(d + off * 2, chunk, rsbuf, 1024);
			if(k) (void)audio_batch_raw(rsbuf, k);
			off += chunk;
		}
		return n;
	}
	return audio_batch_raw(d, n);
}

static size_t audio_batch_raw(const int16_t *d, size_t n)
{
	unsigned i;

	if(!g_pcm || !d || !n) return n;
	pthread_mutex_lock(&g_amx);
	for(i = 0; i < n; i++) {
		unsigned k;
		if(g_rw - g_rr >= RING_F) { g_aud_drop += n - i; break; }
		k = (g_rw & RING_MASK) * 2;
		g_ring[k] = d[i * 2];
		g_ring[k + 1] = d[i * 2 + 1];
		g_rw++;
	}
	g_aud_write++;
	{
		static unsigned long acc;
		static unsigned cnt;
		unsigned j;
		for(j = 0; j < n; j++) {
			int v = d[j * 2];
			acc += (unsigned long)(v < 0 ? -v : v);
		}
		if(++cnt >= 400) {
			logf_("aud: rms=%lu frames_rw=%u drops=%lu fails=%lu", acc / (cnt * (unsigned long)n),
			      g_rw - g_rr, g_aud_drop, g_aud_fail);
			acc = 0;
			cnt = 0;
		}
	}
	pthread_cond_signal(&g_acv);
	pthread_mutex_unlock(&g_amx);
	return n;
}

/* Total frames already synthesized but not yet heard: the lock-free app ring
 * plus the frames queued inside ALSA (sampled by the writer thread). The ALSA
 * handle is not thread-safe, so g_alsa_delay is the only cross-thread ALSA
 * datum and is a single aligned long. */
static unsigned long audio_level_total(void)
{
	long dl = g_alsa_delay;
	unsigned long ringv = g_rw - g_rr;
	return ringv + (dl > 0 ? (unsigned long)dl : 0);
}

/* Report audio occupancy to cores that implement buffer-driven video
 * frameskip (beetle-pce-fast). Called before retro_run(): the core samples
 * this state at frame entry.
 *
 * The old implementation reported ring-only occupancy against a fixed 4096
 * mark. The writer thread drains the ring into a 4096-frame ALSA buffer as
 * fast as it can, so the ring sat below that mark almost every frame while
 * ALSA still held ~80 ms of audio. beetle auto then skipped video nearly
 * every frame (forcing one render only every FRAMESKIP_MAX=30), which looked
 * like a slideshow even though sound stayed smooth. Report the real total
 * buffer with low/high hysteresis instead. */
static void audio_report_status(void)
{
#if defined(RETRO_ENVIRONMENT_SET_AUDIO_BUFFER_STATUS_CALLBACK)
	unsigned long level, cap;
	if(!g_audstat_cb) return;
	if(cfg_pce_half) {
		/* Fixed alternate-frame presentation: with FRAMESKIP_MAX=1 the core
		 * skips one frame, renders the next, every time. Audio is still
		 * synthesized on both frames, so sound stays continuous at native
		 * cadence while the panel gets a steady 30 fps. */
		g_aud_und++;
		g_audstat_cb(true, 0, true);
		return;
	}
	if(!g_pcm || !g_arun) { g_audstat_cb(false, 0, false); return; }
	level = audio_level_total();
	if(level < g_aud_min) g_aud_min = level;

	if(g_aud_latch) {
		if(level >= g_aud_high) g_aud_latch = 0;
		else { g_aud_latch = 1; g_aud_und++; }
	} else if(level <= g_aud_low) {
		g_aud_latch = 1;
		g_aud_und++;
	}

	cap = RING_F + (cfg_aud_buf > 0 ? (unsigned long)cfg_aud_buf : 1600UL);
	g_audstat_cb(true,
	             (unsigned)(100u * level / cap),
	             g_aud_latch ? true : false);
#endif
}

static void audio_sample(int16_t l, int16_t r)
{
	if(!g_pcm) return;
	g_stage[g_stage_n * 2] = l;
	g_stage[g_stage_n * 2 + 1] = r;
	if(++g_stage_n == 256) {
		unsigned n = g_stage_n;
		g_stage_n = 0;
		(void)audio_batch(g_stage, n);
	}
}

/* ---------- input ---------- */
static uint16_t g_joy;    /* libretro joypad bitmask handed to the core */
static uint16_t g_pk;     /* physical buttons, as PK_* bits */
static uint16_t g_latch;  /* presses seen since the last core frame */
static int g_infd = -1;

/* On a 1.15" handheld a quick tap can be shorter than one frame: press and
 * release both land in evdev before the core ever samples the pad, so g_joy
 * already reads "released" and the jump never happens. Latching every press
 * for at least one frame is what makes short taps reliable. */

/* libretro joypad ids */
#define EV_B      0
#define EV_Y      1
#define EV_SELECT 2
#define EV_START  3
#define EV_UP     4
#define EV_DOWN   5
#define EV_LEFT   6
#define EV_RIGHT  7
#define EV_A      8
#define EV_X      9
#define EV_L      10
#define EV_R      11

/* physical buttons on this handheld - exactly seven keys, no SELECT */
enum { PK_BTN1, PK_BTN2, PK_START, PK_UP, PK_DOWN, PK_LEFT, PK_RIGHT, PK_COUNT };

/* Default is what the labels say: button 1 = A, button 2 = B. Every entry can
 * be overridden in retro.cfg ("btn1=B", "btn2=A", "dpad=invert", ...), so a
 * unit with different wiring - or a player who simply prefers the other way
 * round - can be fixed by editing a text file instead of reflashing a core. */
static int g_map[PK_COUNT] = { EV_A, EV_B, EV_START, EV_UP, EV_DOWN, EV_LEFT, EV_RIGHT };
static int g_dpadmin, g_dpdlr;   /* the two d-pad axes can be flipped separately */
/* 0 = hold 1+2, 1 = hold START, 2 = no synth SELECT, 3 = START + d-pad held,
 * 4 = short configurable chord (default START+LEFT) with anchor suppression */
static int g_selmode = 3;

/* select=CHORD settings. g_chord[] holds up to SEL_CHORD_MAX groups, each a
 * bitmask of physical PK_* keys; '|' separates groups and '+' joins keys.
 * The chord is START-anchored: START is held back for g_chordwin frames while
 * the group is decided so a plain START press does not open a menu first. */
#define SEL_CHORD_MAX 4
static uint16_t g_chord[SEL_CHORD_MAX];
static int g_nchord;
static int g_chordwin = 5;        /* decision window in core frames (~83ms) */
static int g_chordswallow = 1;    /* mute chord member keys while deciding */
static int g_chordsend = 0;       /* 0 = SELECT only, 1 = also send START */

static void chord_parse(const char *s);  /* defined below keymap_load */

static int retro_name_to_id(const char *s)
{
	static const char *names[] = { "B", "Y", "SELECT", "START", "UP", "DOWN",
	                               "LEFT", "RIGHT", "A", "X", "L", "R" };
	int i;
	for(i = 0; i < 12; i++)
		if(!strcasecmp(s, names[i])) return i;
	if(!strcasecmp(s, "NONE") || !strcasecmp(s, "OFF")) return -1;
	return -99;      /* unknown: leave the default alone */
}

static int evcode_to_pk(int code)
{
	switch(code) {
	case BTN_TL: case BTN_SOUTH: case KEY_Z: case KEY_ENTER: case KEY_SPACE:
		return PK_BTN1;
	case BTN_TR: case BTN_EAST: case KEY_X: case KEY_LEFTCTRL:
		return PK_BTN2;
	case BTN_START:
		return PK_START;
	case BTN_DPAD_UP: case KEY_UP:
		return PK_UP;
	case BTN_DPAD_DOWN: case KEY_DOWN:
		return PK_DOWN;
	case BTN_DPAD_LEFT: case KEY_LEFT:
		return PK_LEFT;
	case BTN_DPAD_RIGHT: case KEY_RIGHT:
		return PK_RIGHT;
	default:
		return -1;
	}
}

static void keymap_load(void)
{
	char v[32], cb[128], sv[24];
	int id, tmp;

	cfg_str("btn1", "A", v, sizeof(v));
	if((id = retro_name_to_id(v)) != -99) g_map[PK_BTN1] = id;
	cfg_str("btn2", "B", v, sizeof(v));
	if((id = retro_name_to_id(v)) != -99) g_map[PK_BTN2] = id;
	cfg_str("start", "START", v, sizeof(v));
	if((id = retro_name_to_id(v)) != -99) g_map[PK_START] = id;
	cfg_str("select", "STARTDIR", v, sizeof(v));
	if(!strcasecmp(v, "START")) g_selmode = 1;
	else if(!strcasecmp(v, "STARTDIR") || !strcasecmp(v, "START+DIR")) g_selmode = 3;
	else if(!strcasecmp(v, "BOTH") || !strcasecmp(v, "AB")) g_selmode = 0;
	else if(!strcasecmp(v, "CHORD") || !strcasecmp(v, "COMBO")) g_selmode = 4;
	else if(!strcasecmp(v, "NONE") || !strcasecmp(v, "OFF")) g_selmode = 2;
	else g_selmode = 3;

	/* CHORD mode parameters (also parsed harmlessly in other modes) */
	cfg_str("selectcombo", "START+LEFT", cb, sizeof(cb));
	chord_parse(cb);
	g_chordwin = cfg_get("selectwindow", 5);
	if(g_chordwin < 0 || g_chordwin > 60) g_chordwin = 5;
	g_chordswallow = cfg_get("selectswallow", 1) ? 1 : 0;
	cfg_str("selectsend", "select", sv, sizeof(sv));
	g_chordsend = (!strcasecmp(sv, "startselect") || !strcasecmp(sv, "start+select")) ? 1 : 0;
	cfg_str("dpad", "normal", v, sizeof(v));
	g_dpadmin = !strcasecmp(v, "invert") ? 1 : cfg_get("dpadmin", 0);
	cfg_str("dpadlr", "normal", v, sizeof(v));
	g_dpdlr = !strcasecmp(v, "invert") ? 1 : cfg_get("dpdlr", 0);
	if(g_dpadmin) {
		tmp = g_map[PK_UP]; g_map[PK_UP] = g_map[PK_DOWN]; g_map[PK_DOWN] = tmp;
	}
	if(g_dpdlr) {
		tmp = g_map[PK_LEFT]; g_map[PK_LEFT] = g_map[PK_RIGHT]; g_map[PK_RIGHT] = tmp;
	}
}

/* Physical button name -> PK_* bit, for chord configuration. Directions and
 * START use their libretro-ish names; face buttons accept 1/2 and A/B where A
 * means physical button 1 and B physical button 2 (panel labels, not the
 * remapped libretro target). */
static int pk_name_bit(const char *s)
{
	if(!strcasecmp(s, "START")) return 1 << PK_START;
	if(!strcasecmp(s, "UP"))    return 1 << PK_UP;
	if(!strcasecmp(s, "DOWN"))  return 1 << PK_DOWN;
	if(!strcasecmp(s, "LEFT"))  return 1 << PK_LEFT;
	if(!strcasecmp(s, "RIGHT")) return 1 << PK_RIGHT;
	if(!strcasecmp(s, "1") || !strcasecmp(s, "BTN1") || !strcasecmp(s, "A"))
		return 1 << PK_BTN1;
	if(!strcasecmp(s, "2") || !strcasecmp(s, "BTN2") || !strcasecmp(s, "B"))
		return 1 << PK_BTN2;
	return 0;
}

/* Parse "START+LEFT|START+RIGHT" into g_chord groups. Allocation-free. */
static void chord_parse(const char *s)
{
	g_nchord = 0;
	if(!s) return;
	for(;;) {
		char name[24];
		int n = 0, bit;
		uint16_t mask = 0;
		while(*s) {
			while(*s == ' ' || *s == '\t') s++;
			n = 0;
			while(*s && *s != '+' && *s != '|' && n < (int)sizeof(name) - 1)
				name[n++] = *s++;
			while(n > 0 && (name[n-1] == ' ' || name[n-1] == '\t')) n--;
			name[n] = 0;
			bit = n ? pk_name_bit(name) : 0;
			if(bit) mask |= (uint16_t)bit;
			if(*s == '+') { s++; continue; }
			break; /* reached '|' or end of string */
		}
		if(mask && g_nchord < SEL_CHORD_MAX)
			g_chord[g_nchord++] = mask;
		if(!*s) break;
		s++; /* skip '|' */
	}
}

static int key_to_retro(int code)
{
	int pk = evcode_to_pk(code);
	if(pk < 0) return -1;
	return g_map[pk];
}

/* Input truth on this unit is split: the EVIOCGKEY bitmap honestly tracks
 * the d-pad and START (their bits toggle), but the two face buttons may sit
 * dead in the bitmap while their events still arrive, and the event stream in
 * turn sometimes loses a release. So both sources are merged:
 *   - every key gets an idle baseline captured once at startup;
 *   - a key whose bitmap bit has been observed to move is bitmap-driven
 *     (press = raw ^ baseline, release debounced over 3 samples);
 *   - a key whose bit never moves is event-driven (face value, 1 = pressed);
 *   - a stuck "pressed" with no events for 10 s is a baseline error: heal it.
 * This is why A/B were dead while the d-pad and START worked: the old code
 * trusted the bitmap for every key. */
#define KSCAN 512
static unsigned char g_kst[KSCAN];    /* reported state, 1 = pressed */
static unsigned char g_kcnt[KSCAN];   /* consecutive bitmap-released samples */
static unsigned char g_kbase[KSCAN];  /* per-key idle level from startup */
static unsigned char g_kseen0[KSCAN]; /* bitmap observed a 0 on this key */
static unsigned char g_kseen1[KSCAN]; /* bitmap observed a 1 on this key */
static double g_tev[KSCAN];           /* last time an event spoke for a key */
static double g_tstuck[KSCAN];        /* since when a never-moving bit says down */
static int g_evpoll;                  /* 1 bitmap works, 0 event-only */
static int g_fkn;                     /* poll tick, drives the FAKEKEYS script */
static int g_fidx = -1;               /* current scripted frame, -1 = not scripting */

static int known7(int c)
{
	return c == BTN_TL || c == BTN_TR || c == BTN_START ||
	       c == KEY_UP || c == KEY_DOWN || c == KEY_LEFT || c == KEY_RIGHT;
}

static int fakekeys_active(void)
{
	static int f = -1;
	if(f < 0) f = (getenv("FAKEKEYS") != NULL);
	return f;
}

/* FAKEKEYS scripted bitmap: emulates the device failure shape - d-pad and
 * START bits toggle normally, the two face-button bits are frozen at their
 * idle level and never move (so their presses can only arrive as events,
 * which input_poll_cb also scripts under FAKEKEYS, keyed by g_fidx). */
static int fakekeys_snapshot(unsigned char *raw)
{
	int up = (g_fidx >= 5 && g_fidx <= 15), st = (g_fidx >= 60 && g_fidx <= 70);
	memset(raw, 0, KSCAN);
	raw[BTN_TL] = 1; raw[BTN_TR] = 1;      /* frozen at idle-high: dead */
	raw[BTN_START] = st ? 0 : 1;
	raw[KEY_UP] = up ? 0 : 1;
	raw[KEY_DOWN] = 1; raw[KEY_LEFT] = 1; raw[KEY_RIGHT] = 1;
	return 0;
}

static int keys_snapshot(unsigned char *raw)
{
	unsigned long bits[0x300 / (8 * sizeof(unsigned long)) + 2];
	int i, w = (int)(8 * sizeof(unsigned long));

	if(g_infd == -2) return fakekeys_snapshot(raw);   /* FAKEKEYS self-test */
	if(g_infd < 0) return -1;
	memset(bits, 0, sizeof(bits));
	if(ioctl(g_infd, EVIOCGKEY(sizeof(bits)), bits) < 0) return -1;
	{
		/* sanity: a real idle bitmap has a handful of bits, never a sea of
		 * ones. If the ioctl "succeeds" but hands back junk, fall back to the
		 * event stream instead of trusting it. */
		int n = 0, k;
		for(k = 0; k < (int)(sizeof(bits) / sizeof(bits[0])); k++)
			n += __builtin_popcountl(bits[k]);
		if(n > 32) return -1;
	}
	for(i = 0; i < KSCAN; i++)
		raw[i] = (unsigned char)((bits[i / w] >> (i % w)) & 1UL);
	return 0;
}

/* Capture the per-key idle baseline once, after the ROM is loaded: by then
 * the finger that launched the game is long off the buttons. Waits for the
 * bitmap to sit still over three samples before trusting it. */
static void keys_baseline(void)
{
	unsigned char raw[KSCAN], prev[KSCAN];
	int i, same = 0;
	double t0 = now_ms();

	memset(prev, 0xA5, sizeof(prev));
	usleep(120000);                      /* let the launch finger leave */
	for(;;) {
		if(now_ms() - t0 > 800.0) break;  /* keep whatever we last saw */
		if(keys_snapshot(raw) == 0) {
			if(memcmp(raw, prev, sizeof(raw)) == 0) {
				if(++same >= 3) break;
			} else {
				same = 0;
				memcpy(prev, raw, sizeof(raw));
			}
		}
		usleep(40000);
	}
	memcpy(g_kbase, prev, sizeof(g_kbase));
	memset(g_kseen0, 0, sizeof(g_kseen0));
	memset(g_kseen1, 0, sizeof(g_kseen1));
	for(i = 0; i < KSCAN; i++) { if(prev[i]) g_kseen1[i] = 1; else g_kseen0[i] = 1; }
	memset(g_kst, 0, sizeof(g_kst));
	memset(g_kcnt, 0, sizeof(g_kcnt));
	logf_("keys: baseline bits=%d tl=%d tr=%d st=%d up=%d dn=%d lf=%d rt=%d",
	      prev[BTN_TL] + prev[BTN_TR] + prev[BTN_START] + prev[KEY_UP] +
	      prev[KEY_DOWN] + prev[KEY_LEFT] + prev[KEY_RIGHT],
	      prev[BTN_TL], prev[BTN_TR], prev[BTN_START], prev[KEY_UP],
	      prev[KEY_DOWN], prev[KEY_LEFT], prev[KEY_RIGHT]);
}

/* A bitmap-driven key is only trusted once its bit has actually moved at
 * least once; a bit that never moves carries no information (face buttons on
 * this unit report a frozen 1) and that key falls back to the event stream. */
static int bitmap_driven(int i)
{
	if(fakekeys_active()) {
		/* in the scripted self-test only the moving keys are bitmap-driven,
		 * the frozen face-button bits must stay event-driven */
		if(i == BTN_TL || i == BTN_TR) return 0;
		return known7(i);
	}
	return g_kseen0[i] && g_kseen1[i];
}

/* Mode 4: short START-anchored chord SELECT. Runs after g_pk/g_joy rebuild.
 * START is muted during a short decision window so a chord does not first open
 * the game's START menu; if a configured group completes we emit SELECT, and
 * optionally START too (some games save on START+SELECT, e.g. Oracle Zelda).
 * A quick START tap without a chord is replayed as a short pulse on release.
 * Non-START members are muted only while START is held in the window, so normal
 * d-pad/face play outside a chord adds no latency. */
static void select_chord_frame(void)
{
	static int anchor_down, timer, did_fire, expired, pulse;
	int start = (g_pk & (1u << PK_START)) ? 1 : 0;
	uint16_t extra = 0, mute;
	int i, b, chord_now = 0;

	if(g_nchord <= 0) return;
	for(i = 0; i < g_nchord; i++)
		extra |= g_chord[i];
	extra &= (uint16_t)~(1u << PK_START);

	if(pulse > 0) {
		b = g_map[PK_START];
		if(b >= 0) g_joy |= (uint16_t)(1u << b);
		pulse--;
	}

	if(!start) {
		if(anchor_down && g_chordswallow && !did_fire && !expired &&
		   timer <= g_chordwin && pulse == 0)
			pulse = 3;
		anchor_down = 0; timer = 0; did_fire = 0; expired = 0;
		return;
	}

	if(!anchor_down) {
		anchor_down = 1; timer = 0; did_fire = 0; expired = 0; pulse = 0;
	}
	timer++;

	for(i = 0; i < g_nchord; i++) {
		if((g_pk & g_chord[i]) == g_chord[i]) { chord_now = 1; break; }
	}

	if(!expired && chord_now)
		did_fire = 1;
	if(timer >= g_chordwin && !did_fire && !chord_now)
		expired = 1;

	if(g_chordswallow && !expired) {
		mute = (uint16_t)((1u << PK_START) | extra);
		for(i = 0; i < PK_COUNT; i++) {
			if(mute & (1u << i)) {
				b = g_map[i];
				if(b >= 0) g_joy &= (uint16_t)~(1u << b);
			}
		}
	}

	if(did_fire && chord_now) {
		g_joy |= (uint16_t)(1u << EV_SELECT);
		if(g_chordsend == 1) {
			b = g_map[PK_START];
			if(b >= 0) g_joy |= (uint16_t)(1u << b);
		}
	}
}

/* ---- instant save-state hot chords (frontend only) ----
 * Independent of SELECT synthesis. A short multi-key chord requests a state
 * save/load; while held, its member keys (including latched taps) are muted so
 * the game never sees START/d-pad leakage. The actual serialize/unserialize
 * runs on a frame boundary in the main loop, never inside the input poll. */
static uint16_t g_st_savemask, g_st_loadmask;
static int g_st_enable = 1;
static volatile int g_state_req;   /* 1 = save, 2 = load; consumed by main loop */
static unsigned g_st_held;         /* bit0 save chord latched, bit1 load chord */

static void state_mute_pk(uint16_t mask)
{
	int i, b;
	for(i = 0; i < PK_COUNT; i++) {
		if(!(mask & (1u << i))) continue;
		b = g_map[i];
		if(b >= 0) {
			g_joy &= (uint16_t)~(1u << b);
			g_latch &= (uint16_t)~(1u << b);
		}
	}
}

static void state_chord_frame(void)
{
	int hit;
	if(!g_st_enable) return;

	if(g_st_savemask) {
		hit = ((g_pk & g_st_savemask) == g_st_savemask);
		if(hit) {
			if(!(g_st_held & 1u)) { g_state_req = 1; g_st_held |= 1u; }
			state_mute_pk(g_st_savemask);
		} else g_st_held &= ~1u;
	}
	if(g_st_loadmask) {
		hit = ((g_pk & g_st_loadmask) == g_st_loadmask);
		if(hit) {
			if(!(g_st_held & 2u)) { g_state_req = 2; g_st_held |= 2u; }
			state_mute_pk(g_st_loadmask);
		} else g_st_held &= ~2u;
	}
}

static void input_poll_cb(void)
{
	static unsigned char raw[KSCAN];
	struct input_event ev;
	int i, bit, pk;
	double now = now_ms();

	if(g_infd < 0 && !fakekeys_active()) return;

	if(keys_snapshot(raw) == 0) {
		if(!g_evpoll) { g_evpoll = 1; logf_("keys: bitmap poll ok"); }
		for(i = 0; i < KSCAN; i++) {
			if(!known7(i)) continue;
			if(raw[i] != g_kbase[i]) {
				/* the bit moved away from its idle level: that IS a press.
				 * remember the movement so this key becomes bitmap-driven */
				if(raw[i]) g_kseen1[i] = 1; else g_kseen0[i] = 1;
				g_kst[i] = 1;
				g_kcnt[i] = 0;
				g_tstuck[i] = 0;
			} else if(bitmap_driven(i)) {
				if(g_kst[i] && ++g_kcnt[i] >= 3) { g_kst[i] = 0; g_kcnt[i] = 0; }
			} else {
				/* never moved: no information from the bitmap for this key */
			}
		}
		/* keep the event queue from growing without bound */
		while(read(g_infd, &ev, sizeof(ev)) == (ssize_t)sizeof(ev)) { }
	}

	if(1) {
		/* events always speak, even when the bitmap works: they carry the
		 * face buttons on this unit and they arrive instantly */
		if(fakekeys_active()) {
			/* scripted events for the host self-test, keyed by frame index:
			 * BTN_TL (button 1) held frames 20-25, BTN_TR (button 2) held
			 * frames 30-40 - presses the frozen bitmap cannot report */
			if(g_fidx == 20) { g_kst[BTN_TL] = 1; }
			if(g_fidx == 26) { g_kst[BTN_TL] = 0; }
			if(g_fidx == 30) { g_kst[BTN_TR] = 1; }
			if(g_fidx == 41) { g_kst[BTN_TR] = 0; }
			g_fkn++;
		}
		while(read(g_infd, &ev, sizeof(ev)) == (ssize_t)sizeof(ev)) {
			if(ev.type != EV_KEY || ev.code < 0 || ev.code >= KSCAN) continue;
			if(!known7(ev.code)) continue;
			g_tev[ev.code] = now;
			if(bitmap_driven(ev.code)) continue;   /* bitmap owns this key */
			if(ev.value == 0) { g_kst[ev.code] = 0; g_kcnt[ev.code] = 0; }
			else g_kst[ev.code] = 1;
		}
	}

	/* heal a bitmap-driven key stuck "down" with no activity for 10 s: the
	 * baseline was wrong for it (captured mid-press), so give up on it */
	for(i = 0; i < KSCAN; i++) {
		if(!known7(i) || !g_kst[i]) continue;
		if(g_tstuck[i] == 0) g_tstuck[i] = now;
		else if(now - g_tstuck[i] > 10000.0) {
			g_kst[i] = 0;
			logf_("keys: heal stuck %d", i);
			g_tstuck[i] = 0;
		}
	}

	/* rebuild from the snapshot - never accumulate, so nothing can stick */
	g_pk = 0; g_joy = 0;
	for(i = 0; i < KSCAN; i++) {
		if(!g_kst[i]) continue;
		pk = evcode_to_pk(i);
		if(pk < 0) continue;
		g_pk |= (uint16_t)(1u << pk);
		bit = g_map[pk];
		if(bit >= 0) g_joy |= (uint16_t)(1u << bit);
	}
	/* SELECT synthesis. Mode 4 is the short configurable chord state machine;
	 * the legacy hold modes remain for select=BOTH/START/STARTDIR. */
	if(g_selmode == 4) {
		select_chord_frame();
	} else {
		static int sel_hold;
		int want = 0;
		if(g_selmode == 1)
			want = (g_pk & (1u << PK_START)) ? 1 : 0;
		else if(g_selmode == 3) {
			int dir = (g_pk & ((1u << PK_UP) | (1u << PK_DOWN) |
			                   (1u << PK_LEFT) | (1u << PK_RIGHT))) ? 1 : 0;
			want = ((g_pk & (1u << PK_START)) && dir) ? 1 : 0;
		}
		else if(g_selmode == 0)
			want = ((g_pk & (1u << PK_BTN1)) && (g_pk & (1u << PK_BTN2))) ? 1 : 0;
		if(want) {
			if(sel_hold < 1000) sel_hold++;
			if(sel_hold >= 30) g_joy |= (uint16_t)(1u << EV_SELECT);
		} else sel_hold = 0;
	}
	state_chord_frame(); /* instant save-state chords: mute + request */
	g_latch |= g_joy;    /* keep a tap shorter than one frame visible */
}

static int16_t input_state_cb(unsigned port, unsigned device, unsigned index, unsigned id)
{
	(void)port; (void)device; (void)index;
	return ((g_joy | g_latch) & (1u << id)) ? 1 : 0;
}

/* ---------- environment ---------- */
static char g_savedir[256] = "/mnt/UDISK/system/retro/save";

static bool env_cb(unsigned cmd, void *data)
{
	switch(cmd) {
	case RETRO_ENVIRONMENT_SET_PIXEL_FORMAT:
		if(data) g_pixfmt = *(const enum retro_pixel_format *)data;
		return true;
	case RETRO_ENVIRONMENT_GET_SYSTEM_DIRECTORY:
		*(const char **)data = g_sysdir;
		return true;
	case RETRO_ENVIRONMENT_GET_SAVE_DIRECTORY:
		*(const char **)data = g_savedir;
		return true;
	case RETRO_ENVIRONMENT_GET_CAN_DUPE:
		*(bool *)data = true;
		return true;
	case RETRO_ENVIRONMENT_GET_VARIABLE:
		if(data) {
			const char *key = ((struct retro_variable *)data)->key;
			if(key && !strcasecmp(key, "gambatte_gb_colorization"))
				((struct retro_variable *)data)->value = cfg_palette;
			else if(key && !strcmp(key, "pce_fast_frameskip")) {
				static const char *const fsmode[3] = { "off", "auto", "manual" };
				int m = cfg_core_fskip;
				if(m < 0 || m > 2) m = 1;
				((struct retro_variable *)data)->value = fsmode[m];
			} else
				((struct retro_variable *)data)->value = NULL;
		}
		return true;
	case RETRO_ENVIRONMENT_GET_VARIABLE_UPDATE:
		*(bool *)data = false;
		return true;
	case RETRO_ENVIRONMENT_GET_LANGUAGE:
		if(data) *(unsigned *)data = RETRO_LANGUAGE_ENGLISH;
		return true;
#if defined(RETRO_ENVIRONMENT_SET_AUDIO_BUFFER_STATUS_CALLBACK)
	case RETRO_ENVIRONMENT_SET_AUDIO_BUFFER_STATUS_CALLBACK:
		g_audstat_cb = data
			? ((const struct retro_audio_buffer_status_callback *)data)->callback
			: NULL;
		logf_("audstat: core buffer-status callback %s", data ? "registered" : "cleared");
		return true;
#endif
	case RETRO_ENVIRONMENT_GET_LOG_INTERFACE:
		return false;
	case RETRO_ENVIRONMENT_GET_INPUT_BITMASKS:
		return false;
	case RETRO_ENVIRONMENT_GET_AUDIO_VIDEO_ENABLE:
		/* bit0 = video, bit1 = audio: cores that get no answer assume "all off" */
		if(data) *(int *)data = 3;
		return true;
	case RETRO_ENVIRONMENT_GET_GAME_INFO_EXT:
		/* honest answer: we only hand the core a plain buffer */
		return false;
	default:
		/* libretro convention: unhandled = false, so cores fall back to
		   the plain retro_game_info path instead of trusting garbage */
		return false;
	}
}

/* ---------- helpers ---------- */
static double now_ms(void)
{
	struct timespec ts;
	clock_gettime(CLOCK_MONOTONIC, &ts);
	return (double)ts.tv_sec * 1000.0 + (double)ts.tv_nsec / 1000000.0;
}

static int dump_ppm(const char *rom, unsigned w, unsigned h)
{
	char path[600];
	FILE *o;
	unsigned x, y;
	snprintf(path, sizeof(path), "%s.ppm", rom);
	o = fopen(path, "wb");
	if(!o) return -1;
	fprintf(o, "P6\n%u %u\n255\n", w, h);
	for(y = 0; y < h; y++)
		for(x = 0; x < w; x++) {
			uint32_t c;
			if(g_src16_ok) {
				uint16_t p16 = g_src16[(size_t)y * g_src16_pitch + x];
				c = ((uint32_t)(p16 & 0xF800u) << 8) | ((uint32_t)(p16 & 0x07E0u) << 5) |
				    ((uint32_t)(p16 & 0x001Fu) << 3);
			} else {
				c = g_frame[(size_t)y * CORE_MAX_W + x];
			}
			fputc((c >> 16) & 0xff, o);
			fputc((c >> 8) & 0xff, o);
			fputc(c & 0xff, o);
		}
	fclose(o);
	return 0;
}

/* ---------- interactive framebuffer ---------- */
static unsigned char *g_fb;
static int g_fbw, g_fbh, g_fbstride, g_fbbpp, g_fbfd = -1;
/* the part of the framebuffer that is actually on the glass */
#define VIS_W 240
#define VIS_H 180
static int g_dw, g_dh, g_dx, g_dy;
/* mapping tables are indexed by PANEL pixels, not by core pixels */
static int g_sx0[FB_W], g_sx1[FB_W];
static int g_sy0[FB_H], g_sy1[FB_H];
static int g_cy;         /* first source row actually shown (overscan trim) */
static int g_shown_h;    /* number of source rows mapped onto the panel */
static int g_lay_w = -1, g_lay_h = -1;   /* geometry the tables were built for */
static int g_fake;       /* 1 = render into a panel-sized RAM buffer (desktop test) */
static uint32_t *g_fakebuf;

static void sysfs_wr(const char *path, const char *val)
{
	int fd = open(path, O_WRONLY);
	if(fd < 0) return;
	if(write(fd, val, strlen(val)) < 0) { /* ignore */ }
	close(fd);
}

/* Speaker amplifier enable line, verified live against the stock app: it
 * exports GPIO 128 and drives it OUT high. The stock app is the only thing
 * that raises this pin; without it the codec PCM/DMA runs normally but the
 * external speaker amplifier stays powered down and no sound comes out.
 * Other GPIOs the stock app exports (1, 105, 132) are inputs (detect /
 * interrupt) and must not be touched. */
static void amp_enable(void)
{
	char p[128];

	if(access("/sys/class/gpio/gpio128/direction", F_OK) != 0) {
		snprintf(p, sizeof(p), "128");
		sysfs_wr("/sys/class/gpio/export", p);
		usleep(80000);
	}
	snprintf(p, sizeof(p), "/sys/class/gpio/gpio128/direction");
	sysfs_wr(p, "out");
	snprintf(p, sizeof(p), "/sys/class/gpio/gpio128/value");
	sysfs_wr(p, "1");
	logf_("amp: gpio128 enabled (out high)");
}

/* Bring the panel up exactly like the stock SEGA app: 12.5kHz backlight PWM
 * and lcdporch=24. Without these the LCD only shows a faint glow. */
static void panel_init(void)
{
	if(access("/sys/class/pwm/pwmchip0/pwm0", F_OK) != 0) {
		sysfs_wr("/sys/class/pwm/pwmchip0/export", "0");
		usleep(120000);
	}
	sysfs_wr("/sys/class/pwm/pwmchip0/pwm0/period", "80000");
	sysfs_wr("/sys/class/pwm/pwmchip0/pwm0/duty_cycle", "80000");
	sysfs_wr("/sys/class/pwm/pwmchip0/pwm0/enable", "1");
	sysfs_wr("/sys/kernel/screen_update/lcdporch", "24");
}

static int fb_open(void)
{
	struct fb_var_screeninfo vi;
	if(getenv("NOFB")) { logline("fb: skipped (NOFB)"); return 0; }
	struct fb_fix_screeninfo fi;
	void *m;
	size_t maplen;

	if(g_fake) {
		g_fakebuf = (uint32_t *)calloc((size_t)FB_W * FB_H, 4);
		if(!g_fakebuf) return -5;
		g_fb = (unsigned char *)g_fakebuf;
		g_fbw = FB_W; g_fbh = FB_H;
		g_fbbpp = 32; g_fbstride = FB_W * 4;
		return 0;
	}

	panel_init();
	g_fbfd = open("/dev/fb0", O_RDWR);
	if(g_fbfd < 0) return -1;
	memset(&vi, 0, sizeof(vi));
	if(ioctl(g_fbfd, FBIOGET_VSCREENINFO, &vi) < 0) return -2;
	/* never call FBIOPUT_VSCREENINFO here: the panel owns its mode */
	if(ioctl(g_fbfd, FBIOGET_FSCREENINFO, &fi) < 0) return -3;
	g_fbw = (int)vi.xres;
	g_fbh = (int)vi.yres;
	g_fbbpp = (int)vi.bits_per_pixel;
	g_fbstride = (int)(fi.line_length ? fi.line_length : (unsigned)(g_fbw * (g_fbbpp / 8)));
	maplen = (size_t)g_fbstride * (vi.yres_virtual ? vi.yres_virtual : (unsigned)g_fbh);
	m = mmap(NULL, maplen, PROT_READ | PROT_WRITE, MAP_SHARED, g_fbfd, 0);
	if(m == MAP_FAILED) return -4;
	g_fb = (unsigned char *)m;
	return 0;
}

/*
 * Pick how the core's picture is placed on the 256x238 panel.
 *   - fits exactly 2x               -> pixel-perfect 2x
 *   - narrower than the panel       -> fill the width (non-integer upscale, like GB 150%)
 *   - fits 1:1                      -> pixel-perfect 1:1, letterboxed
 *   - a few lines too tall (<= +16) -> trim overscan instead of squeezing
 *   - wider than the panel (MD 320) -> downscale, averaged in blit()
 */
/* Paint the DMG/GBC shell bitmap onto the glass before the game picture.
 * Index 0 in the packed bitmap is transparent (the 160x144 game window); every
 * other slot maps through that border's 16-color RGB565 palette. Only drawn in
 * 1:1 mode when border=on. The packed data stores two 4-bit indices per byte:
 * even pixel low nibble, odd pixel high nibble. */
static void paint_border(void)
{
	const unsigned char *img;
	const unsigned short *pal;
	int x, y;

	if(!g_fb) return;
	if(cfg_cgb) { img = border_gbc; pal = border_gbc_pal; }
	else        { img = border_dmg; pal = border_dmg_pal; }

	for(y = 0; y < BORDER_H; y++) {
		if(y >= g_fbh) break;
		uint32_t *row = (uint32_t *)(g_fb + (size_t)y * g_fbstride);
		for(x = 0; x < BORDER_W; x++) {
			unsigned idx;
			unsigned char pack = img[((size_t)y * BORDER_W + x) >> 1];
			if(x & 1) idx = pack >> 4;
			else      idx = pack & 0x0F;
			if(idx == 0) continue;   /* game window: leave what is there */
			unsigned short c5 = pal[idx];
			unsigned r = (c5 >> 11) & 0x1F;
			unsigned g = (c5 >> 5) & 0x3F;
			unsigned b = c5 & 0x1F;
			r = (r << 3) | (r >> 2);
			g = (g << 2) | (g >> 4);
			b = (b << 3) | (b >> 2);
			if(g_fbbpp != 32) {
				((uint16_t *)row)[x] = (uint16_t)(((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3));
			} else {
				row[x] = (r << 16) | (g << 8) | b;
			}
		}
	}
}

static void layout(void)
{
	int sw = (int)g_fw, sh = (int)g_fh, i;
	/* Only 240x180 of the 256x238 framebuffer is actually on the glass: the
	 * stock app settles on the same numbers (0xf0 x 0xb4). Anything below row
	 * 180 is never scanned out, so lay games out inside that window only. */
	const int vw = VIS_W, vh = VIS_H;
	if(!sw || !sh) { sw = CORE_MAX_W; sh = CORE_MAX_H; }
	g_cy = 0;
	g_shown_h = sh;
	if(g_scale > 0) {
		g_dw = sw * g_scale / 100;
		g_dh = sh * g_scale / 100;
	} else if(cfg_stretch) {
		/* stretch=1 in retro.cfg: fill the glass and accept the distortion */
		g_dw = vw; g_dh = vh;
	} else {
		/* Keep the core's own aspect ratio. The glass is 240x180 (4:3) but GB
		 * is 160x144 (10:9): stretching it edge to edge made every sprite 20%
		 * too wide. Fit inside the glass and letterbox the leftover instead -
		 * GB lands on 200x180, FC on 192x180, SMS on exactly 240x180. */
		g_dw = vw;
		g_dh = (int)((long)sh * (long)vw / sw);
		if(g_dh > vh) {
			g_dh = vh;
			g_dw = (int)((long)sw * (long)vh / sh);
		}
	}
	if(g_dw > vw) g_dw = vw;
	if(g_dh > vh) g_dh = vh;
	if(g_dw < 1) g_dw = 1;
	if(g_dh < 1) g_dh = 1;

	/* sample ranges: one source pixel when 1:1/upscaling, a box when downscaling */
	for(i = 0; i < g_dw; i++) {
		int a = i * sw / g_dw, b = (i + 1) * sw / g_dw;
		if(b <= a) b = a + 1;
		if(b > sw) b = sw;
		if(a >= sw) a = sw - 1;
		g_sx0[i] = a; g_sx1[i] = b;
	}
	for(i = 0; i < g_dh; i++) {
		int a = g_cy + i * g_shown_h / g_dh;
		int b = g_cy + (i + 1) * g_shown_h / g_dh;
		if(b <= a) b = a + 1;
		if(b > g_cy + g_shown_h) b = g_cy + g_shown_h;
		g_sy0[i] = a; g_sy1[i] = b;
	}
	g_dx = (g_xoff >= 0) ? g_xoff : (vw - g_dw) / 2;
	g_dy = (g_yoff >= 0) ? g_yoff : (vh - g_dh) / 2;
	if(g_dx < 0) g_dx = 0;
	if(g_dy < 0) g_dy = 0;
	if(g_dx + g_dw > vw) g_dx = vw - g_dw;
	if(g_dy + g_dh > vh) g_dy = vh - g_dh;
	g_lay_w = (int)g_fw;
	g_lay_h = (int)g_fh;
}

/* Rebuilding the sample tables costs ~400 integer divisions, and ARMv5 has no
 * divide instruction at all: only redo it when the core's picture size really
 * changes, not on every single frame. */
static void layout_if_needed(void)
{
	if((int)g_fw != g_lay_w || (int)g_fh != g_lay_h) layout();
}

static void blit(void)
{
	int y, x, xx, yy;
	uint32_t *row;
	static int border_painted;
	if(!g_fb || !g_have_frame) return;
	/* The shell bitmap sits outside the game rectangle and blit() never
	 * touches those pixels, so paint it once after the layout is settled. */
	if(cfg_view_1to1 && cfg_border_on && !border_painted) {
		paint_border();
		border_painted = 1;
	}
	if(g_src16_ok) {
		/* RGB565 direct from the core's surface: one pass, no intermediate
		 * XRGB8888 copy. 1:1 is the common case and is a plain row copy on a
		 * 16bpp panel or a tight 565->888 convert on a 32bpp panel. */
		int one2one = (g_dw == (int)g_fw && g_dh == (int)g_fh);
		for(y = 0; y < g_dh; y++) {
			int dy = g_dy + y;
			if(dy < 0 || dy >= g_fbh) continue;
			if(one2one) {
				const uint16_t *s = g_src16 + (size_t)y * g_src16_pitch;
				if(g_fbbpp == 32) {
					uint32_t *d = (uint32_t *)(g_fb + (size_t)dy * g_fbstride) + g_dx;
					for(x = 0; x < g_dw; x++) {
						uint32_t c16 = s[x];
						d[x] = ((c16 & 0xF800u) << 8) | ((c16 & 0x07E0u) << 5) | ((c16 & 0x001Fu) << 3);
					}
				} else {
					uint16_t *d = (uint16_t *)(g_fb + (size_t)dy * g_fbstride) + g_dx;
					memcpy(d, s, (size_t)g_dw * 2);
				}
				continue;
			}
			{
				int y0 = g_sy0[y], y1 = g_sy1[y];
				const uint16_t *s0 = g_src16 + (size_t)y0 * g_src16_pitch;
				uint32_t *r32 = (uint32_t *)(g_fb + (size_t)dy * g_fbstride);
				uint16_t *r16 = (uint16_t *)r32;
				for(x = 0; x < g_dw; x++) {
					int x0 = g_sx0[x], x1 = g_sx1[x];
					uint32_t v;
					if(x1 - x0 == 1 && y1 - y0 == 1) {
						v = s0[x0];
					} else if(x1 - x0 == 1 && y1 - y0 == 2) {
						uint32_t a = s0[x0], b = s0[g_src16_pitch + x0];
						v = (a & b) + (((a ^ b) & 0xF7DEu) >> 1);
					} else if(x1 - x0 == 2 && y1 - y0 == 1) {
						uint32_t a = s0[x0], b = s0[x0 + 1];
						v = (a & b) + (((a ^ b) & 0xF7DEu) >> 1);
					} else if(x1 - x0 == 2 && y1 - y0 == 2) {
						const uint16_t *s1 = s0 + g_src16_pitch;
						uint32_t a = s0[x0], b = s0[x0 + 1], d = s1[x0], e = s1[x0 + 1];
						uint32_t t0 = (a & b) + (((a ^ b) & 0xF7DEu) >> 1);
						uint32_t t1 = (d & e) + (((d ^ e) & 0xF7DEu) >> 1);
						v = (t0 & t1) + (((t0 ^ t1) & 0xF7DEu) >> 1);
					} else {
						uint32_t r = 0, g = 0, b = 0, n = 0;
						for(yy = y0; yy < y1; yy++) {
							const uint16_t *sr = g_src16 + (size_t)yy * g_src16_pitch;
							for(xx = x0; xx < x1; xx++) {
								uint32_t p = sr[xx];
								r += (p >> 11) & 0x1f;
								g += (p >> 5) & 0x3f;
								b += p & 0x1f;
								n++;
							}
						}
						v = ((r / n) << 11) | ((g / n) << 5) | (b / n);
					}
					if(g_fbbpp == 32) {
						r32[g_dx + x] = ((v & 0xF800u) << 8) | ((v & 0x07E0u) << 5) | ((v & 0x001Fu) << 3);
					} else {
						r16[g_dx + x] = (uint16_t)v;
					}
				}
			}
		}
	} else for(y = 0; y < g_dh; y++) {
		int dy = g_dy + y;
		int y0 = g_sy0[y], y1 = g_sy1[y];
		if(dy < 0 || dy >= g_fbh) continue;
		row = (uint32_t *)(g_fb + (size_t)dy * g_fbstride);
		const uint32_t *s0 = g_frame + (size_t)y0 * CORE_MAX_W;
		for(x = 0; x < g_dw; x++) {
			int x0 = g_sx0[x], x1 = g_sx1[x];
			uint32_t c;
			/* ARMv5 has no divide instruction, and the usual case here is a
			 * 1x2 or 2x2 box, so average packed pixels with the carry-free
			 * (a&b)+(((a^b)&0xfefefefe)>>1) trick instead of three divides. */
			if(x1 - x0 == 1 && y1 - y0 == 1) {
				c = s0[x0];
			} else if(x1 - x0 == 1 && y1 - y0 == 2) {
				const uint32_t *s1 = s0 + CORE_MAX_W;
				uint32_t a = s0[x0], b = s1[x0];
				c = (a & b) + (((a ^ b) & 0xfefefefe) >> 1);
			} else if(x1 - x0 == 2 && y1 - y0 == 1) {
				uint32_t a = s0[x0], b = s0[x0 + 1];
				c = (a & b) + (((a ^ b) & 0xfefefefe) >> 1);
			} else if(x1 - x0 == 2 && y1 - y0 == 2) {
				const uint32_t *s1 = s0 + CORE_MAX_W;
				uint32_t a = s0[x0], b = s0[x0 + 1], d = s1[x0], e = s1[x0 + 1];
				uint32_t t0 = (a & b) + (((a ^ b) & 0xfefefefe) >> 1);
				uint32_t t1 = (d & e) + (((d ^ e) & 0xfefefefe) >> 1);
				c = (t0 & t1) + (((t0 ^ t1) & 0xfefefefe) >> 1);
			} else {
				uint32_t r = 0, g = 0, b = 0, n = 0;
				for(yy = y0; yy < y1; yy++) {
					const uint32_t *sr = g_frame + (size_t)yy * CORE_MAX_W;
					for(xx = x0; xx < x1; xx++) {
						uint32_t p = sr[xx];
						r += (p >> 16) & 0xff;
						g += (p >> 8) & 0xff;
						b += p & 0xff;
						n++;
					}
				}
				c = ((r / n) << 16) | ((g / n) << 8) | (b / n);
			}
			if(g_fbbpp != 32) {
				uint16_t *r16 = (uint16_t *)row;
				r16[g_dx + x] = (uint16_t)((((c >> 19) & 0x1f) << 11) | (((c >> 10) & 0x3f) << 5) | ((c >> 3) & 0x1f));
			} else {
				row[g_dx + x] = c;
			}
		}
	}
	if(g_fake) return;
	/* NO fsync here: on this board fsync(fb) costs hundreds of milliseconds
	 * per frame (it showed up as worst=1200ms and ~25fps on QuickNES). The
	 * framebuffer is ordinary cached memory, so plain stores reach the panel. */
	{
		static int upd = -1;
		if(upd < 0) upd = open("/sys/kernel/screen_update/update", O_WRONLY);
		if(upd >= 0) { if(write(upd, "1\n", 2) < 0) { /* ignore */ } }
	}
}

/* dump the whole panel (256x238) exactly as the handheld would show it */
static int dump_panel(const char *path)
{
	FILE *o = fopen(path, "wb");
	int x, y;
	if(!o) return -1;
	fprintf(o, "P6\n%d %d\n255\n", g_fbw, g_fbh);
	for(y = 0; y < g_fbh; y++) {
		const uint32_t *r = (const uint32_t *)(g_fb + (size_t)y * g_fbstride);
		for(x = 0; x < g_fbw; x++) {
			uint32_t c = r[x];
			fputc((c >> 16) & 0xff, o);
			fputc((c >> 8) & 0xff, o);
			fputc(c & 0xff, o);
		}
	}
	fclose(o);
	return 0;
}

/* synthetic geometry test card: 1px border + 8px frame + 16px grid + corner blocks */
static void pattern_fill(unsigned w, unsigned h)
{
	unsigned x, y;
	for(y = 0; y < h; y++) {
		for(x = 0; x < w; x++) {
			uint32_t c = 0x101010;
			if(x < 8 || y < 8 || x + 8 > w || y + 8 > h) c = 0x0000ff;      /* blue frame */
			if(((x / 16) + (y / 16)) & 1) c = 0x2a2a2a;                     /* grid */
			if(x % 16 == 0 || y % 16 == 0) c = 0x00ff00;                    /* grid lines */
			if(x == 0 || y == 0 || x + 1 == w || y + 1 == h) c = 0xffffff;   /* 1px white border */
			g_frame[(size_t)y * CORE_MAX_W + x] = c;
		}
	}
	/* corner blocks + center cross prove nothing is cropped */
	for(y = 10; y < 22; y++)
		for(x = 10; x < 22; x++) g_frame[(size_t)y * CORE_MAX_W + x] = 0x00ffff;
	for(y = h - 22; y < h - 10; y++)
		for(x = w - 22; x < w - 10; x++) g_frame[(size_t)y * CORE_MAX_W + x] = 0xff00ff;
	for(y = h / 2 - 1; y <= h / 2 + 1; y++)
		for(x = w / 4; x < w * 3 / 4; x++) g_frame[(size_t)y * CORE_MAX_W + x] = 0xffff00;
	g_fw = w; g_fh = h; g_have_frame = 1;
	g_src16_ok = 0;
}

/* ---------- save ram ---------- */
static char g_srmpath[512];
static char g_statepath[512];
static char g_rompath[512];

static void sram_load(void)
{
	FILE *f;
	void *mem = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
	size_t sz = retro_get_memory_size(RETRO_MEMORY_SAVE_RAM);
	if(!mem || !sz || !g_srmpath[0]) return;
	f = fopen(g_srmpath, "rb");
	if(!f) return;
	if(fread(mem, 1, sz, f) != sz) { /* short file is fine */ }
	fclose(f);
}

static void sram_save(void)
{
	FILE *f;
	void *mem = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
	size_t sz = retro_get_memory_size(RETRO_MEMORY_SAVE_RAM);
	if(!mem || !sz || !g_srmpath[0]) return;
	f = fopen(g_srmpath, "wb");
	if(!f) return;
	fwrite(mem, 1, sz, f);
	fclose(f);
}

static void set_paths(const char *rom)
{
	const char *base = strrchr(rom, '/');
	size_t n;
	base = base ? base + 1 : rom;
	n = strcspn(base, ".");
	mkdir(g_sysdir, 0755);
	mkdir(g_savedir, 0755);
	snprintf(g_srmpath, sizeof(g_srmpath), "%s/%.*s.srm", g_savedir, (int)n, base);
	snprintf(g_statepath, sizeof(g_statepath), "%s/%.*s.state", g_savedir, (int)n, base);
}

/* ---------- instant save states ----------
 * One slot per ROM, separate from the battery .srm so an experimental or
 * broken state never touches real save RAM. Layout:
 *   char magic[8] = "GGMST01"; uint32 version; uint32 payload_size; reserved
 * followed by the raw retro_serialize() buffer. Temp file + rename = atomic. */
#define STATE_MAGIC "GGMST01"
#define STATE_HDR 32
#define STATE_MAX (4u * 1024u * 1024u)

static int g_osd_frames;
static uint32_t g_osd_col;

/* Parse a single "START+1+DOWN" group into a PK bitmask; NONE/OFF/empty = 0. */
static uint16_t state_combo_mask(const char *s)
{
	uint16_t m = 0;
	char name[24];
	int n, bit;
	if(!s || !strcasecmp(s, "NONE") || !strcasecmp(s, "OFF")) return 0;
	while(*s) {
		while(*s == ' ' || *s == '\t') s++;
		n = 0;
		while(*s && *s != '+' && n < (int)sizeof(name) - 1) name[n++] = *s++;
		while(n > 0 && (name[n-1] == ' ' || name[n-1] == '\t')) n--;
		name[n] = 0;
		if(n) { bit = pk_name_bit(name); if(bit) m |= (uint16_t)bit; }
		if(*s == '+') { s++; continue; }
		break;
	}
	return m;
}

static void osd_bar(uint32_t col)
{
	g_osd_col = col;
	g_osd_frames = 40;
}

/* Draw a small centered status bar. Called after blit() on shown frames; the
 * next blit repaints over it, so it must be redrawn while g_osd_frames > 0. */
static void osd_draw(void)
{
	int x, y, x0, y0, w = 72, h = 10;
	uint32_t *row;
	if(g_osd_frames <= 0) return;
	g_osd_frames--;
	if(!g_fb || g_fbbpp != 32) return;
	x0 = g_dx + (g_dw > w ? (g_dw - w) / 2 : 2);
	y0 = g_dy + 6;
	if(x0 < 0) x0 = 0;
	if(y0 < 0) y0 = 0;
	for(y = y0; y < y0 + h && y < g_fbh; y++) {
		if(y < 0) continue;
		row = (uint32_t *)(g_fb + (size_t)y * g_fbstride);
		for(x = x0; x < x0 + w && x < g_fbw; x++) {
			if(x >= 0) row[x] = g_osd_col;
		}
	}
	for(x = x0; x < x0 + w && x < g_fbw; x++) {
		if(x < 0) continue;
		if(y0 >= 0 && y0 < g_fbh)
			((uint32_t *)(g_fb + (size_t)y0 * g_fbstride))[x] = 0x00FFFFFFu;
		if(y0 + h - 1 >= 0 && y0 + h - 1 < g_fbh)
			((uint32_t *)(g_fb + (size_t)(y0 + h - 1) * g_fbstride))[x] = 0x00FFFFFFu;
	}
}

static void state_do_save(void)
{
	size_t sz = retro_serialize_size();
	unsigned char *buf;
	FILE *f;
	char tmp[560];
	uint32_t v;

	if(g_statepath[0] == 0 || sz == 0 || sz > STATE_MAX) {
		osd_bar(0x00E02020u);
		logline("state: save rejected (path/size)");
		return;
	}
	buf = (unsigned char *)malloc(STATE_HDR + sz);
	if(!buf) { osd_bar(0x00E02020u); logline("state: save oom"); return; }
	memset(buf, 0, STATE_HDR);
	memcpy(buf, STATE_MAGIC, 8);
	v = 1;  memcpy(buf + 8,  &v, 4);
	v = (uint32_t)sz; memcpy(buf + 12, &v, 4);
	if(!retro_serialize(buf + STATE_HDR, sz)) {
		free(buf); osd_bar(0x00E02020u); logline("state: serialize failed");
		return;
	}
	snprintf(tmp, sizeof(tmp), "%s.tmp", g_statepath);
	f = fopen(tmp, "wb");
	if(!f) {
		free(buf); osd_bar(0x00E02020u);
		logf_("state: tmp open failed: %s", strerror(errno));
		return;
	}
	if(fwrite(buf, 1, STATE_HDR + sz, f) != STATE_HDR + sz) {
		fclose(f); free(buf); osd_bar(0x00E02020u); logline("state: short write");
		return;
	}
	fflush(f);
	fsync(fileno(f));
	fclose(f);
	free(buf);
	if(rename(tmp, g_statepath) != 0) {
		osd_bar(0x00E02020u);
		logf_("state: rename failed: %s", strerror(errno));
		return;
	}
	sram_save();
	osd_bar(0x0020D040u);
	logf_("state: saved %u bytes", (unsigned)sz);
}

static void state_do_load(void)
{
	FILE *f;
	long total;
	size_t sz, rd;
	unsigned char *buf;
	uint32_t ver, hsz;

	if(g_statepath[0] == 0) { osd_bar(0x00E02020u); return; }
	f = fopen(g_statepath, "rb");
	if(!f) { osd_bar(0x00E0C000u); logline("state: no slot"); return; }
	if(fseek(f, 0, SEEK_END) != 0 || (total = ftell(f)) < STATE_HDR) {
		fclose(f); osd_bar(0x00E02020u); logline("state: bad file"); return;
	}
	rewind(f);
	buf = (unsigned char *)malloc((size_t)total);
	if(!buf) { fclose(f); osd_bar(0x00E02020u); logline("state: load oom"); return; }
	rd = fread(buf, 1, (size_t)total, f);
	fclose(f);
	if(rd != (size_t)total || memcmp(buf, STATE_MAGIC, 8) != 0) {
		free(buf); osd_bar(0x00E02020u); logline("state: bad magic/read"); return;
	}
	memcpy(&ver, buf + 8, 4);
	memcpy(&hsz, buf + 12, 4);
	sz = retro_serialize_size();
	if(ver != 1 || hsz != sz || (size_t)total != STATE_HDR + sz) {
		free(buf); osd_bar(0x00E02020u);
		logf_("state: size mismatch file=%u core=%u", (unsigned)hsz, (unsigned)sz);
		return;
	}
	if(!retro_unserialize(buf + STATE_HDR, sz)) {
		free(buf); osd_bar(0x00E02020u); logline("state: unserialize failed"); return;
	}
	free(buf);
	osd_bar(0x002080FFu);
	logf_("state: loaded %u bytes", (unsigned)sz);
}

/* ---------- rom loading (plain or gzip) ----------
 * We link a trimmed zlib (inflate only), so the gz* helpers are not part of
 * libz here; this reader drives inflate() directly. */
typedef struct {
	FILE *f;
	z_stream zs;
	int started, eof, err;
	unsigned char ib[16384];
} GzRd;

static GzRd *gz_open(const char *path)
{
	GzRd *g = (GzRd *)calloc(1, sizeof(*g));
	if(!g) return NULL;
	g->f = fopen(path, "rb");
	if(!g->f) { free(g); return NULL; }
	if(inflateInit2(&g->zs, 15 + 32) != Z_OK) { fclose(g->f); free(g); return NULL; }
	g->started = 1;
	return g;
}

static int gz_avail(GzRd *g)
{
	int n;
	if(g->eof || g->err) return 0;
	n = (int)fread(g->ib, 1, sizeof(g->ib), g->f);
	if(n <= 0) { g->eof = 1; return 0; }
	g->zs.next_in = g->ib;
	g->zs.avail_in = (unsigned)n;
	return n;
}

static int gz_read(GzRd *g, void *out, unsigned n)
{
	unsigned total = 0;
	if(!g || g->err) return -1;
	g->zs.next_out = (unsigned char *)out;
	g->zs.avail_out = n;
	while(total < n) {
		int rc;
		if(g->zs.avail_in == 0 && !gz_avail(g)) {
			if(g->err) return -1;
			break;
		}
		rc = inflate(&g->zs, Z_NO_FLUSH);
		if(rc == Z_STREAM_END) { g->eof = 1; break; }
		if(rc != Z_OK && rc != Z_BUF_ERROR) { g->err = rc; return -1; }
		if(g->zs.avail_out == 0) break;
		if(rc == Z_BUF_ERROR && g->zs.avail_in == 0) continue;
	}
	total = n - g->zs.avail_out;
	return (int)total;
}

static void gz_close(GzRd *g)
{
	if(!g) return;
	if(g->started) inflateEnd(&g->zs);
	if(g->f) fclose(g->f);
	free(g);
}

static int load_rom_file(const char *path, void **out, size_t *outsz)
{
	size_t len = strlen(path);
	if(len > 3 && !strcasecmp(path + len - 3, ".gz")) {
		GzRd *g = gz_open(path);
		size_t cap = 1u << 20, got = 0;
		unsigned char *buf;
		if(!g) return -1;
		buf = (unsigned char *)malloc(cap);
		if(!buf) { gz_close(g); return -1; }
		for(;;) {
			int n;
			if(got == cap) {
				unsigned char *nb;
				cap <<= 1;
				nb = (unsigned char *)realloc(buf, cap);
				if(!nb) { free(buf); gz_close(g); return -1; }
				buf = nb;
			}
			n = gz_read(g, buf + got, (unsigned)(cap - got));
			if(n < 0) { free(buf); gz_close(g); return -1; }
			if(n == 0) break;
			got += (size_t)n;
		}
		gz_close(g);
		*out = buf;
		*outsz = got;
		return 0;
	}
	{
		FILE *f = fopen(path, "rb");
		long sz;
		if(!f) return -1;
		fseek(f, 0, SEEK_END);
		sz = ftell(f);
		fseek(f, 0, SEEK_SET);
		if(sz <= 0) { fclose(f); return -1; }
		*out = malloc((size_t)sz);
		if(!*out) { fclose(f); return -1; }
		if(fread(*out, 1, (size_t)sz, f) != (size_t)sz) { fclose(f); return -1; }
		fclose(f);
		*outsz = (size_t)sz;
		return 0;
	}
}

static void logline(const char *s)
{
	char p[300];
	FILE *f;
	snprintf(p, sizeof(p), "%s/log.txt", g_sysdir);
	f = fopen(p, "a");
	if(!f) return;
	fprintf(f, "%s\n", s);
	fclose(f);
}

static void logf_(const char *fmt, ...)
{
	char b[300];
	va_list ap;
	va_start(ap, fmt);
	vsnprintf(b, sizeof(b), fmt, ap);
	va_end(ap);
	logline(b);
}

int main(int argc, char **argv)
{
	static struct retro_system_av_info av;
	struct retro_game_info info;
	const char *rom;
	const char *shot = NULL, *pat = NULL;
	const char *cli_mode = NULL;
	long frames = 0, i;
	int rc;

	if(argc < 2) {
		fprintf(stderr, "usage: %s <rom|pattern> [--frames N] [--scale P] [--sysdir DIR]\n"
		        "       [--fakefb] [--shot FILE] [--pattern WxH]\n", argv[0]);
		return 2;
	}
	setvbuf(stdout, NULL, _IONBF, 0);
	setvbuf(stderr, NULL, _IONBF, 0);
	rom = argv[1];
	{
		int ai;
		fprintf(stderr, "retroapp start pid=%d argc=%d", (int)getpid(), argc);
		for(ai = 0; ai < argc; ai++) fprintf(stderr, " [%s]", argv[ai]);
		fprintf(stderr, "\n");
		fflush(stderr);
	}
	install_fatal_handlers();
	for(i = 2; i < argc; i++) {
		if(!strcmp(argv[i], "--frames") && i + 1 < argc) frames = atol(argv[++i]);
		else if(!strcmp(argv[i], "--scale") && i + 1 < argc) g_scale = atoi(argv[++i]);
		else if(!strcmp(argv[i], "--fakefb")) g_fake = 1;
		else if(!strcmp(argv[i], "--shot") && i + 1 < argc) shot = argv[++i];
		else if(!strcmp(argv[i], "--pattern") && i + 1 < argc) pat = argv[++i];
		else if(!strcmp(argv[i], "--border")) cfg_border_on = 1;
		else if(!strcmp(argv[i], "--noborder")) cfg_border_on = 0;
		else if(!strcmp(argv[i], "--cgb")) cfg_cgb = 1;
		else if(!strcmp(argv[i], "--mixdump") || !strcmp(argv[i], "--mixroute") || !strcmp(argv[i], "--mixroute-tone") || !strcmp(argv[i], "--regdump")) { cli_mode = argv[i]; }
		else if(!strcmp(argv[i], "--sysdir") && i + 1 < argc) {
			snprintf(g_sysdir, sizeof(g_sysdir), "%s", argv[++i]);
			snprintf(g_savedir, sizeof(g_savedir), "%s/save", g_sysdir);
		}
	}

	g_frame = calloc((size_t)CORE_MAX_W * CORE_MAX_H, 4);
	if(!g_frame) return 3;

	if(cli_mode) {
		char p[300];
		snprintf(p, sizeof(p), "%s/audio_diag.txt", g_sysdir);
		g_dg = fopen(p, "w");
		if(!g_dg) g_dg = stderr;
		if(!strcmp(cli_mode, "--mixdump")) mix_dump("initial");
		else if(!strcmp(cli_mode, "--regdump")) {
			dump_file2("/sys/kernel/debug/asoc/audiocodec/1c23c00.codec/dapm/Playback");
			dump_codec_regs("stock-live");
		}
		else if(!strcmp(cli_mode, "--mixroute") || !strcmp(cli_mode, "--mixroute-tone")) {
			if(mix_open() == 0) { mix_route_good(); snd_mixer_handle_events(g_mx); mix_dump("after-route"); }
			if(!strcmp(cli_mode, "--mixroute-tone")) {
				cli_rate_session(48000, "live-48k");
				cli_rate_session(44100, "live-44k");
				if(g_mx) mix_dump("after-tone");
			}
			if(g_mx) { snd_mixer_close(g_mx); g_mx = NULL; }
		}
		if(g_dg && g_dg != stderr) fclose(g_dg);
		g_dg = NULL;
		return 0;
	}

	if(pat) {
		/* geometry self-test: no core involved, only the panel mapping */
		unsigned pw = 256, ph = 224;
		sscanf(pat, "%ux%u", &pw, &ph);
		if(!pw || !ph || pw > CORE_MAX_W || ph > CORE_MAX_H) {
			fprintf(stderr, "pattern %ux%u does not fit core canvas %dx%d\n", pw, ph, CORE_MAX_W, CORE_MAX_H);
			return 2;
		}
		g_fake = 1;
		if(g_scale > 0) cfg_view_1to1 = 1;   /* headless pattern self-test */
		if(fb_open() != 0) { fprintf(stderr, "panel buffer failed\n"); return 8; }
		pattern_fill(pw, ph);
		layout();
		blit();
		printf("pattern %ux%u -> %dx%d at %d,%d (panel %dx%d%s)\n",
		       pw, ph, g_dw, g_dh, g_dx, g_dy, g_fbw, g_fbh,
		       g_cy ? ", overscan trimmed" : "");
		rc = dump_panel(shot ? shot : "panel.ppm");
		return rc == 0 ? 0 : 7;
	}

	/* Read presentation-related cfg BEFORE retro_load_game: the core queries
	 * env_cb (GET_VARIABLE) during load_game, so palette/view/border must be
	 * resolved before env_cb is registered, otherwise colorization falls back
	 * to the static default and menu changes never reach the core. */
	cfg_str("view", "fit", cfg_view, sizeof(cfg_view));
	cfg_str("border", "on", cfg_border, sizeof(cfg_border));
	cfg_str("palette", "disabled", cfg_palette, sizeof(cfg_palette));
	cfg_view_1to1 = !strcasecmp(cfg_view, "1:1") || !strcasecmp(cfg_view, "11");
	cfg_border_on = strcasecmp(cfg_border, "off") != 0;

	retro_set_environment(env_cb);
	retro_set_video_refresh(video_refresh);
	retro_set_audio_sample(audio_sample);
	retro_set_audio_sample_batch(audio_batch);
	retro_set_input_poll(input_poll_cb);
	retro_set_input_state(input_state_cb);
	retro_init();

	{
		void *buf = NULL;
		size_t sz = 0;
		size_t len = strlen(rom);
		if(load_rom_file(rom, &buf, &sz) != 0) {
			fprintf(stderr, "cannot open %s\n", rom);
			logline("rom open failed");
			return 4;
		}
		memset(&info, 0, sizeof(info));
		/* cores such as GPGX pick the system from the file extension, so a
		 * ".gz" tail must not reach them: present the inner name instead. */
		snprintf(g_rompath, sizeof(g_rompath), "%s", rom);
		if(len > 3 && !strcasecmp(g_rompath + len - 3, ".gz")) g_rompath[len - 3] = 0;
		info.path = g_rompath;
		info.data = buf;
		info.size = sz;
	}
	g_pstage = "load";
	if(!retro_load_game(&info)) {
		fprintf(stderr, "core refused %s\n", rom);
		logline("core refused rom");
		return 6;
	}
	retro_get_system_av_info(&av);
	set_paths(g_rompath);
	g_pstage = "loaded";
	printf("core=%s rom=%s %ux%u fps=%.3f\n", CORE_NAME, g_rompath,
	       av.geometry.base_width, av.geometry.base_height, av.timing.fps);
	cfg_audio = cfg_get("audio", 1);

	/* instant save-state chords. NONE/empty disables that side. Physical key
	 * names: 1/2 are panel buttons (1 maps to libretro B, 2 to A by default). */
	{
		char sc[64];
		g_st_enable = cfg_get("stateenable", 1);
		cfg_str("statecombo", "START+1+DOWN", sc, sizeof(sc));
		g_st_savemask = state_combo_mask(sc);
		cfg_str("loadcombo", "START+1+UP", sc, sizeof(sc));
		g_st_loadmask = state_combo_mask(sc);
		logf_("state: en=%d savemask=%04x loadmask=%04x",
		      g_st_enable, (unsigned)g_st_savemask, (unsigned)g_st_loadmask);
	}
	cfg_vol = cfg_get("vol", 50);
	cfg_wheel = cfg_get("wheel", 1);
	cfg_adc_inv = cfg_get("adcinv", 0);
	cfg_adc_min = cfg_get("adcmin", 200);
	cfg_adc_max = cfg_get("adcmax", 4000);
	cfg_boost_pct = cfg_get("boost", 500);
	cfg_wheel_auto = cfg_get("wheelauto", 1);
	cfg_adc_span = cfg_get("adcspan", 80);
	if(cfg_boost_pct < 100) cfg_boost_pct = 100;
	if(cfg_boost_pct > 600) cfg_boost_pct = 600;
	cfg_str("adcpath", "/sys/devices/soc/1c24800.tp_adc/value",
	        cfg_adc_path, sizeof(cfg_adc_path));
	logf_("wheel cfg: en=%d auto=%d inv=%d win=%d..%d span=%d boost=%d%% path=%s",
	      cfg_wheel, cfg_wheel_auto, cfg_adc_inv, cfg_adc_min, cfg_adc_max,
	      cfg_adc_span, cfg_boost_pct, cfg_adc_path);
	cfg_skip = cfg_get("frameskip", 0);
	/* PCE on ARM926 runs near its budget and spikes; give its ALSA ring more
	 * headroom by default. Other cores stay on the stock low-latency values.
	 * audperiod/audbuf in retro.cfg override for any core. */
	cfg_aud_per = cfg_get("audperiod", strcmp(CORE_NAME, "PCE") == 0 ? 1024 : 0);
	cfg_aud_buf = cfg_get("audbuf", strcmp(CORE_NAME, "PCE") == 0 ? 4096 : 0);
	if(cfg_aud_per < 0 || cfg_aud_per > 16384) cfg_aud_per = 0;
	if(cfg_aud_buf < 0 || cfg_aud_buf > 131072) cfg_aud_buf = 0;
	if(cfg_aud_buf && cfg_aud_per && cfg_aud_buf < cfg_aud_per * 2)
		cfg_aud_buf = cfg_aud_per * 4;
	cfg_core_fskip = cfg_get("coreframeskip", strcmp(CORE_NAME, "PCE") == 0 ? 1 : 0);
	if(cfg_core_fskip < 0 || cfg_core_fskip > 2) cfg_core_fskip = 1;
	/* PCE screen_update write costs ~6.7 ms per presented frame, so a full
	 * 60 Hz present path cannot fit the 16.7 ms frame budget on ARM926.
	 * Deterministic alternate-frame rendering (core frameskip max 1) keeps
	 * emulation, input and audio at 59.82 Hz while presenting a steady 30 fps
	 * and leaves CPU headroom, instead of oscillating between "render all"
	 * (below real time, audio buffer drains) and "skip half" (recovers). */
	cfg_pce_half = cfg_get("pcehalf", strcmp(CORE_NAME, "PCE") == 0 ? 1 : 0);
	if(cfg_pce_half) cfg_pce_half = 1;
	/* audunder = optional explicit LOW watermark in output frames for the
	 * total (ring+ALSA) buffer. 0/absent = one ALSA period; the release mark
	 * adds two periods of hysteresis so skip state does not chatter. */
	cfg_aud_under = cfg_get("audunder", 0);
	if(cfg_aud_under < 0 || cfg_aud_under > (int)RING_F) cfg_aud_under = 0;
	{
		unsigned long per = cfg_aud_per > 0 ? (unsigned long)cfg_aud_per
			: (strcmp(CORE_NAME, "PCE") == 0 ? 1024UL : 200UL);
		g_aud_low  = cfg_aud_under > 0 ? (unsigned long)cfg_aud_under : per;
		g_aud_high = g_aud_low + per * 2;
		if(g_aud_high <= g_aud_low) g_aud_high = g_aud_low * 3;
		g_aud_min = ~0UL;
	}
	cfg_rate = cfg_get("rate", 0);
	cfg_fps = cfg_get("fps", 0);
	cfg_stretch = cfg_get("stretch", 0);
	cfg_scale = cfg_get("scale", 0);
	cfg_xoff = cfg_get("xoff", -1);
	cfg_yoff = cfg_get("yoff", -1);
	{
		const char *dot = strrchr(g_rompath, '.');
		cfg_cgb = dot && !strcasecmp(dot, ".gbc");
	}
	/* an explicit --scale CLI still overrides the view config */
	if(!g_scale) {
		g_scale = cfg_view_1to1 ? 100 : cfg_scale;
	}
	g_xoff = cfg_xoff;
	g_yoff = cfg_yoff;
	keymap_load();
	logf_("cfg: audio=%d vol=%d rate=%d frameskip=%d fps=%d stretch=%d view=%s scale=%d border=%s cgb=%d palette=%s xoff=%d yoff=%d",
	      cfg_audio, cfg_vol, cfg_rate, cfg_skip, cfg_fps, cfg_stretch, cfg_view,
	      g_scale, cfg_border, cfg_cgb, cfg_palette, g_xoff, g_yoff);
	logf_("audskip: core=%d low=%lu high=%lu per=%d buf=%d undercfg=%d half=%d",
	      cfg_core_fskip, g_aud_low, g_aud_high, cfg_aud_per, cfg_aud_buf,
	      cfg_aud_under, cfg_pce_half);
	logf_("keys: btn1=%d btn2=%d start=%d up=%d down=%d left=%d right=%d dpadmin=%d dpadlr=%d selmode=%d",
	      g_map[PK_BTN1], g_map[PK_BTN2], g_map[PK_START], g_map[PK_UP], g_map[PK_DOWN],
	      g_map[PK_LEFT], g_map[PK_RIGHT], g_dpadmin, g_dpdlr, g_selmode);
	g_pstage = "audio";
	if(!g_fake && cfg_audio && !getenv("NOAUDIO")) audio_sweep();
	if(!g_fake && cfg_audio && !getenv("NOAUDIO"))
		audio_open(cfg_rate > 0 ? (unsigned)cfg_rate : (unsigned)(av.timing.sample_rate + 0.5));
	if(g_pcm) audio_ping();
	g_pstage = "run";
	fprintf(stderr, "dbg: audio stage done (pcm=%s)\n", g_pcm ? "on" : "off");

	if(frames > 0) {
		double t0 = now_ms();
		if(g_fake) {
			if(fb_open() != 0) { fprintf(stderr, "panel buffer failed\n"); return 8; }
			/* layout() runs once we know the real picture size (first frame) */
		}
		if(fakekeys_active()) { g_infd = -2; keys_baseline(); }   /* self-test path: run the poll loop too */
		fprintf(stderr, "dbg: loop enter frames=%ld fake=%d\n", frames, g_fake);
		for(i = 0; i < frames; i++) {
			g_fidx = (int)i;               /* script frame for FAKEKEYS */
			input_poll_cb();
			if(fakekeys_active() && (i == 5 || i == 10 || i == 15 || i == 20 || i == 21 || i == 25 || i == 26 || i == 30 || i == 33 || i == 40 || i == 41 || i == 60 || i == 61 || i == 70 || i == 75))
				logf_("fkevent i=%ld pk=%04x joy=%04x latch=%04x", i, g_pk, g_joy, g_latch);
			retro_run();
			if((i % 10) == 9) fprintf(stderr, "dbg: frame %ld\n", i + 1);
			if(g_fake && i + 1 == frames) { layout_if_needed(); blit(); }
		}
		fprintf(stderr, "dbg: loop done\n");
		printf("ran %ld frames in %.0f ms (%.1f fps equivalent)\n",
		       frames, now_ms() - t0, frames * 1000.0 / (now_ms() - t0));
		rc = g_have_frame ? dump_ppm(rom, g_fw, g_fh) : -1;
		if(g_fake && g_have_frame) {
			char pb[600];
			snprintf(pb, sizeof(pb), "%s.panel.ppm", rom);
			dump_panel(shot ? shot : pb);
			printf("panel %dx%d <- core %ux%u at %d,%d scale %dx%d%s\n",
			       g_fbw, g_fbh, g_fw, g_fh, g_dx, g_dy, g_dw, g_dh,
			       g_cy ? " (overscan trimmed)" : "");
		}
		sram_save();
		retro_unload_game();
		retro_deinit();
		return rc == 0 ? 0 : 7;
	}

	/* ---------- interactive ---------- */
	{
		double frame_ms, acc, t0, lastsave, worst = 0, worst_blit = 0;
		double run_sum = 0, blit_sum = 0;
		unsigned long nfr = 0, skipped = 0;
		unsigned long pvf = 0, pvn = 0, pbs = 0, pu = 0;
		int skip = 0;
		char lb[128];

		if(fb_open() != 0) { fprintf(stderr, "no framebuffer\n"); logline("fb open failed"); return 8; }
		logf_("fb: %dx%d bpp=%d stride=%d", g_fbw, g_fbh, g_fbbpp, g_fbstride);
		g_infd = open("/dev/input/event0", O_RDONLY | O_NONBLOCK);
		keys_baseline();
		layout();
		sram_load();

		snprintf(lb, sizeof(lb), "start %s %ux%u -> %dx%d at %d,%d fps=%.2f",
			 rom, g_fw, g_fh, g_dw, g_dh, g_dx, g_dy, av.timing.fps);
		logline(lb);

		frame_ms = 1000.0 / (cfg_fps > 1 ? cfg_fps : (av.timing.fps > 1.0 ? av.timing.fps : 60.0));
		t0 = now_ms();
		acc = t0;
		lastsave = t0;

		for(;;) {
			double tn = now_ms();
			int quit;

			if(tn - acc >= frame_ms - 1.0) {
				double t1;
				int64_t run_start;

				/* quit: physical START + button 2 + UP held for ~1.6s. Three
				 * keys including a direction is not a combo any game uses; the
				 * old START+2 and 1+2 variants both fired by accident (B is a
				 * game button, and 1+2 is pressed together in plenty of games). */
				{
					static int combo = 0;
					uint16_t need = (uint16_t)((1u << PK_START) | (1u << PK_BTN2) |
					                          (1u << (g_dpadmin ? PK_DOWN : PK_UP)));
					if((g_pk & need) == need) {
						if(combo == 96) logline("quit combo START+2+UP fired");
						if(combo > 96) { quit = 1; break; }
						combo++;
					} else combo = 0;
					quit = 0;
				}

				run_start = (int64_t)now_ms();
				g_vid_new = 0;
				audio_report_status();
				retro_run();
				g_latch = 0;      /* one frame of contact is enough */
				if(g_state_req) {
					int req = g_state_req;
					g_state_req = 0;
					if(req == 1) state_do_save();
					else if(req == 2) state_do_load();
				}
				t1 = now_ms();
				nfr++;
				run_sum += t1 - run_start;
				if(t1 - run_start > worst) worst = t1 - run_start;

				{
					double b0 = now_ms(), bd;
					int draw_due = (!cfg_skip || (nfr % (unsigned long)(cfg_skip + 1)) == 0);
					layout_if_needed();
					/* No fresh frame from the core and no OSD active: the panel
					 * already shows this picture, so skip the upscale/convert and
					 * the screen update write. While an OSD bar is up, keep the
					 * normal path so it is painted and later erased by a full blit. */
					if(draw_due && (g_vid_new || g_osd_frames > 0)) {
						blit();
						osd_draw();
					} else {
						if(!draw_due) skipped++;
						if(draw_due && !g_vid_new && g_osd_frames <= 0) g_blit_skip++;
						osd_draw();
					}
					bd = now_ms() - b0;
					blit_sum += bd;
					if(bd > worst_blit) worst_blit = bd;
				}

				/* keep a per-run perf trail in log.txt so input lag can be
				 * traced to a core-limited or a blit-limited frame rate */
				if((nfr % 120) == 0) {
					char pb[320];
					unsigned long dvf = g_vid_frames - pvf;
					unsigned long dvn = g_vid_null - pvn;
					unsigned long dbs = g_blit_skip - pbs;
					unsigned long du  = g_aud_und - pu;
					unsigned long alast = audio_level_total();
					unsigned long amin = (g_aud_min == ~0UL) ? 0UL : g_aud_min;
					snprintf(pb, sizeof(pb),
					         "perf n=%lu fps=%.1f avg=%.1fms run=%.1fms max=%.1fms avgblit=%.1fms bmax=%.1fms joy=%04x vid=%lu vnull=%lu bskip=%lu und=%lu aud=%lu/%lu",
					         nfr, nfr * 1000.0 / (now_ms() - t0),
					         (now_ms() - t0) / (double)nfr, run_sum / 120.0, worst, blit_sum / 120.0,
					         worst_blit, (unsigned)g_joy, dvf, dvn, dbs, du, alast, amin);
					logline(pb);
					pvf = g_vid_frames; pvn = g_vid_null;
					pbs = g_blit_skip;  pu = g_aud_und;
					g_aud_min = ~0UL;
					worst = 0; worst_blit = 0; run_sum = 0; blit_sum = 0;
				}

				/* No adaptive downclock: halving the cadence also halves the
				 * audio the core produces, so the picture would crawl and the
				 * sound would drop out. A slow frame just runs late. */

				acc += frame_ms;
				if(now_ms() - acc > frame_ms * 4) acc = now_ms();
				if(now_ms() - lastsave > 15000.0) { sram_save(); lastsave = now_ms(); }

				if(quit) break;
			} else {
				input_poll_cb();
				usleep(500);
			}
		}
		sram_save();
		snprintf(lb, sizeof(lb), "stop frames=%lu skipped=%lu worst=%.1fms avg=%.1fms",
			 nfr, skipped, worst, (now_ms() - t0) / (double)(nfr ? nfr : 1));
		logline(lb);
		logf_("audio: writes=%lu drops=%lu fails=%lu", g_aud_write, g_aud_drop, g_aud_fail);
	}
	audio_close();
	retro_unload_game();
	retro_deinit();
	return 0;
}