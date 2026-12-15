/* routeprobe: does flipping every playback leg switch via the alsa mixer
 * raise the codec bias / enable the output legs on this vendor BSP?
 *
 * Stage A: dump default bias + regs + leg switches.
 * Stage B: apply the historical "route_good" switch set, handle events,
 *          re-dump.
 * Stage C: open PCM, prepare/start, fill tone, re-dump.
 *
 * NOTE: this vendor alsa-lib exposes both snd_mixer_selem_get_name(elem)
 * (reads straight off the element) and snd_mixer_selem_id_get_name(id)
 * (reads off the shared id object). We use the elem direct getter to avoid
 * the shared-id overwrite that collapsed matching onto the first element.
 * Dynamic link vendor libasound.so.2. No fb/input. */
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <unistd.h>
#include <stdint.h>

typedef struct _snd_pcm snd_pcm_t;
typedef struct _snd_mixer snd_mixer_t;
typedef struct _snd_mixer_elem snd_mixer_elem_t;

extern int snd_mixer_open(snd_mixer_t **, int);
extern int snd_mixer_attach(snd_mixer_t *, const char *);
extern int snd_mixer_selem_register(snd_mixer_t *, void *, void **);
extern int snd_mixer_load(snd_mixer_t *);
extern int snd_mixer_handle_events(snd_mixer_t *);
extern int snd_mixer_close(snd_mixer_t *);
extern snd_mixer_elem_t *snd_mixer_first_elem(snd_mixer_t *);
extern snd_mixer_elem_t *snd_mixer_elem_next(snd_mixer_elem_t *);
extern const char *snd_mixer_selem_get_name(snd_mixer_elem_t *);
extern int snd_mixer_selem_has_playback_switch(snd_mixer_elem_t *);
extern int snd_mixer_selem_get_playback_switch(snd_mixer_elem_t *, int, int *);
extern int snd_mixer_selem_set_playback_switch_all(snd_mixer_elem_t *, int);
extern int snd_mixer_selem_has_playback_volume(snd_mixer_elem_t *);
extern int snd_mixer_selem_get_playback_volume(snd_mixer_elem_t *, int, long *);
extern int snd_mixer_selem_set_playback_volume(snd_mixer_elem_t *, int, long);

extern int snd_pcm_open(snd_pcm_t **, const char *, int, int);
extern int snd_pcm_close(snd_pcm_t *);
extern int snd_pcm_hw_params_any(snd_pcm_t *, void *);
extern int snd_pcm_hw_params_set_access(snd_pcm_t *, void *, int);
extern int snd_pcm_hw_params_set_format(snd_pcm_t *, void *, int);
extern int snd_pcm_hw_params_set_channels(snd_pcm_t *, void *, unsigned);
extern int snd_pcm_hw_params_set_rate_near(snd_pcm_t *, void *, unsigned *, int *);
extern int snd_pcm_hw_params_set_period_size_near(snd_pcm_t *, void *, unsigned long *, int *);
extern int snd_pcm_hw_params_set_buffer_size_near(snd_pcm_t *, void *, unsigned long *, int *);
extern int snd_pcm_hw_params(snd_pcm_t *, void *);
extern int snd_pcm_sw_params_current(snd_pcm_t *, void *);
extern int snd_pcm_sw_params(snd_pcm_t *, void *);
extern int snd_pcm_sw_params_set_start_threshold(snd_pcm_t *, void *, unsigned long);
extern int snd_pcm_sw_params_set_stop_threshold(snd_pcm_t *, void *, unsigned long);
extern int snd_pcm_sw_params_set_avail_min(snd_pcm_t *, void *, unsigned long);
extern int snd_pcm_prepare(snd_pcm_t *);
extern int snd_pcm_start(snd_pcm_t *);
extern long snd_pcm_writei(snd_pcm_t *, const void *, unsigned long);

#define PLAYBACK 0
#define RW 3
#define S16_LE 2
#define NORESAMPLE 0x90000

static snd_mixer_t *gmx;

static void cat(const char *p, const char *tag)
{
    FILE *f = fopen(p, "r");
    if (!f) { fprintf(stderr, "[%s] %s: open fail\n", tag, p); return; }
    char l[160];
    fprintf(stderr, "--- %s %s ---\n", tag, p);
    while (fgets(l, sizeof(l), f)) fprintf(stderr, "%s", l);
    fclose(f);
}

static void dump_state(const char *tag)
{
    cat("/sys/kernel/debug/asoc/audiocodec/dapm/bias_level", tag);
    cat("/sys/devices/soc/1c23c00.codec/audio_reg_debug/audio_reg", tag);
}

static void leg_dump(const char *tag)
{
    snd_mixer_elem_t *e;
    fprintf(stderr, "=== legs %s ===\n", tag);
    for (e = snd_mixer_first_elem(gmx); e; e = snd_mixer_elem_next(e)) {
        const char *n = snd_mixer_selem_get_name(e);
        int sw = -1; long v = 0;
        if (!n) continue;
        if (!strstr(n, "Speaker") && !strstr(n, "Mux") && !strstr(n, "chan") &&
            !strstr(n, "channel") && !strstr(n, "analog") && !strstr(n, "mute") &&
            !strstr(n, "head phone") && !strstr(n, "Headphone") && !strstr(n, "hpout") &&
            !strstr(n, "source")) continue;
        if (snd_mixer_selem_has_playback_switch(e))
            snd_mixer_selem_get_playback_switch(e, 0, &sw);
        if (snd_mixer_selem_has_playback_volume(e))
            snd_mixer_selem_get_playback_volume(e, 0, &v);
        fprintf(stderr, "  sw=%d vol=%ld  %s\n", sw, v, n);
    }
}

static snd_mixer_elem_t *find(const char *a, const char *b)
{
    snd_mixer_elem_t *e;
    for (e = snd_mixer_first_elem(gmx); e; e = snd_mixer_elem_next(e)) {
        const char *n = snd_mixer_selem_get_name(e);
        if (!n) continue;
        if (strcmp(n, a) == 0 || (b && strcmp(n, b) == 0)) return e;
    }
    return NULL;
}

static void by_name(const char *a, const char *b, int on)
{
    snd_mixer_elem_t *e = find(a, b);
    if (!e) { fprintf(stderr, "  MISSING switch: %s\n", a); return; }
    if (snd_mixer_selem_has_playback_switch(e)) {
        int r = snd_mixer_selem_set_playback_switch_all(e, on);
        fprintf(stderr, "  set sw %d  (%s) rc=%d\n", on, a, r);
    }
}

static void by_vol(const char *a, long v)
{
    snd_mixer_elem_t *e = find(a, NULL);
    if (!e) { fprintf(stderr, "  MISSING vol: %s\n", a); return; }
    if (snd_mixer_selem_has_playback_volume(e)) {
        int r = snd_mixer_selem_set_playback_volume(e, 0, v);
        fprintf(stderr, "  set vol %ld  (%s) rc=%d\n", v, a, r);
    }
}

static void apply_route(void)
{
    by_name("dac: left chanel en", "dac: left chanle en", 1);
    by_name("dac: right chanel en", NULL, 1);
    by_name("dac: left analog output mixer en", NULL, 1);
    by_name("dac: right analog output mixer en", NULL, 1);
    by_name("dac: left mute", NULL, 0);
    by_name("dac: right mute", NULL, 0);
    by_name("dac: left mixer mute: left dac", NULL, 1);
    by_name("dac: left mixer mute: right dac", NULL, 1);
    by_name("dac: right mixer mute: left dac", NULL, 1);
    by_name("dac: right mixer mute: right dac", NULL, 1);
    by_name("dac: left mixer mute: FM", NULL, 0);
    by_name("dac: left mixer mute: linein", NULL, 0);
    by_name("dac: left mixer mute: mic", NULL, 0);
    by_name("dac: right mixer mute: FM", NULL, 0);
    by_name("dac: right mixer mute: linein", NULL, 0);
    by_name("dac: right mixer mute: mic", NULL, 0);
    by_name("dac: left hpout to right hpout", NULL, 0);
    by_name("dac: right hpout to left hpout", NULL, 0);
    by_name("hp left source select: 0-dac, 1-mixer", NULL, 0);
    by_name("hp right source select: 0-dac, 1-mixer", NULL, 0);
    by_name("head phone power", NULL, 1);
    by_name("Headphone", NULL, 1);
    by_name("External Speaker", NULL, 1);
    by_name("SPK_L Mux Left Mixer en", NULL, 1);
    by_name("SPK_R Mux Right Mixer en", NULL, 1);
    by_vol("dac digital volume", 63);
    by_vol("head phone volume", 63);
}

int main(void)
{
    int rc;
    if (snd_mixer_open(&gmx, 0) < 0) { fprintf(stderr, "mixer open fail\n"); return 1; }
    if (snd_mixer_attach(gmx, "hw:0") < 0) { fprintf(stderr, "attach fail\n"); return 1; }
    snd_mixer_selem_register(gmx, NULL, NULL);
    snd_mixer_load(gmx);

    dump_state("A-default");
    leg_dump("A-default");

    fprintf(stderr, "=== applying route_good ===\n");
    apply_route();
    snd_mixer_handle_events(gmx);
    dump_state("B-after-route");
    leg_dump("B-after-route");

    snd_pcm_t *pcm = NULL;
    unsigned rate = 48000, per = 200, buf = 1600;
    int dir = 0;
    unsigned char hw[1024] __attribute__((aligned(16)));
    unsigned char swb[512] __attribute__((aligned(16)));
    static int16_t tone[200 * 2];
    unsigned long phase = 0;
    const unsigned long step = (48000UL << 32) / 1000;
    long ok = 0;

    rc = snd_pcm_open(&pcm, "hw:0,0", PLAYBACK, NORESAMPLE);
    fprintf(stderr, "open rc=%d\n", rc);
    if (rc < 0) return 1;
    memset(hw, 0, sizeof(hw));
    snd_pcm_hw_params_any(pcm, hw);
    snd_pcm_hw_params_set_access(pcm, hw, RW);
    snd_pcm_hw_params_set_format(pcm, hw, S16_LE);
    snd_pcm_hw_params_set_channels(pcm, hw, 2);
    snd_pcm_hw_params_set_rate_near(pcm, hw, &rate, &dir);
    snd_pcm_hw_params_set_period_size_near(pcm, hw, &per, &dir);
    snd_pcm_hw_params_set_buffer_size_near(pcm, hw, &buf, &dir);
    snd_pcm_hw_params(pcm, hw);
    memset(swb, 0, sizeof(swb));
    snd_pcm_sw_params_current(pcm, swb);
    snd_pcm_sw_params_set_start_threshold(pcm, swb, per);
    snd_pcm_sw_params_set_stop_threshold(pcm, swb, buf);
    snd_pcm_sw_params_set_avail_min(pcm, swb, per);
    snd_pcm_sw_params(pcm, swb);
    snd_pcm_prepare(pcm);
    rc = snd_pcm_start(pcm);
    fprintf(stderr, "start rc=%d\n", rc);
    for (int k = 0; k < 120; k++) {
        for (unsigned i = 0; i < 200; i++) {
            int32_t v = (phase >> 31) ? 12000 : -12000;
            tone[i*2] = (int16_t)v; tone[i*2+1] = (int16_t)v;
            phase += step;
        }
        long w = snd_pcm_writei(pcm, tone, 200);
        if (w == 200) ok++;
    }
    fprintf(stderr, "DONE ok=%ld\n", ok);
    dump_state("C-after-run");
    leg_dump("C-after-run");
    snd_pcm_close(pcm);
    snd_mixer_close(gmx);
    return 0;
}
