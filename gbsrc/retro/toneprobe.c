/* toneprobe: static musl binary, dlopen the device vendor libasound.so.2
 * (alsa-lib 1.1.8) at runtime, open hw:0,0 with stock params and play a
 * 1kHz sine. Isolates whether the vendor ALSA stack can play when loaded
 * beside our static musl, vs our statically linked alsa-lib 1.2.11. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <dlfcn.h>
#include <stdint.h>

typedef struct _pcm pcm_t;

static int  (*p_open)(pcm_t **, const char *, int, int);
static int  (*p_any)(pcm_t *, void *);
static int  (*p_acc)(pcm_t *, void *, int);
static int  (*p_fmt)(pcm_t *, void *, int);
static int  (*p_ch)(pcm_t *, void *, unsigned);
static int  (*p_rate)(pcm_t *, void *, unsigned *, int *);
static int  (*p_per)(pcm_t *, void *, unsigned long *, int *);
static int  (*p_buf)(pcm_t *, void *, unsigned long *);
static int  (*p_params)(pcm_t *, void *);
static long (*p_writei)(pcm_t *, const void *, unsigned long);
static int  (*p_recover)(pcm_t *, int, int);
static long (*p_avail)(pcm_t *);
static int  (*p_close)(pcm_t *);

static void *loadone(void *h, const char *sym, const char *tag)
{
	void *f = dlsym(h, sym);
	if(!f) printf("missing %s\n", sym);
	else printf("got %-28s -> %p\n", tag, f);
	return f;
}

int main(int argc, char **argv)
{
	void *h;
	pcm_t *pcm = NULL;
	unsigned char hwbuf[1024] __attribute__((aligned(16)));
	void *hw = hwbuf;
	unsigned rate = 48000;
	unsigned long per = 200, buf = 1600;
	int dir = 0, rc, i, chunks, total;
	static int16_t chunk[512 * 2];
	double phase = 0, step;
	const char *dev = argc > 1 ? argv[1] : "hw:0,0";
	int mode = argc > 2 ? atoi(argv[2]) : 0x90000;

	h = dlopen("/usr/lib/libasound.so.2", RTLD_NOW);
	if(!h) h = dlopen("libasound.so.2", RTLD_NOW);
	if(!h) { printf("dlopen failed: %s\n", dlerror()); return 1; }
	printf("dlopen ok\n");

	p_open   = loadone(h, "snd_pcm_open", "open");
	p_any    = loadone(h, "snd_pcm_hw_params_any", "any");
	p_acc    = loadone(h, "snd_pcm_hw_params_set_access", "access");
	p_fmt    = loadone(h, "snd_pcm_hw_params_set_format", "format");
	p_ch     = loadone(h, "snd_pcm_hw_params_set_channels", "channels");
	p_rate   = loadone(h, "snd_pcm_hw_params_set_rate_near", "rate");
	p_per    = loadone(h, "snd_pcm_hw_params_set_period_size_near", "period");
	p_buf    = loadone(h, "snd_pcm_hw_params_set_buffer_size_near", "buffer");
	p_params = loadone(h, "snd_pcm_hw_params", "apply");
	p_writei = loadone(h, "snd_pcm_writei", "writei");
	p_recover= loadone(h, "snd_pcm_recover", "recover");
	p_avail  = loadone(h, "snd_pcm_avail_update", "avail");
	p_close  = loadone(h, "snd_pcm_close", "close");
	if(!p_open||!p_any||!p_acc||!p_fmt||!p_ch||!p_rate||!p_per||!p_buf||
	   !p_params||!p_writei||!p_recover||!p_avail||!p_close) goto bad;

	rc = p_open(&pcm, dev, 0, mode);
	printf("open %s mode=0x%x rc=%d\n", dev, mode, rc);
	if(rc < 0) goto bad;

	memset(hwbuf, 0, sizeof(hwbuf));
	if((rc = p_any(pcm, hw)) < 0) { printf("any rc=%d\n", rc); goto bad; }
	if((rc = p_acc(pcm, hw, 3)) < 0) { printf("acc rc=%d\n", rc); goto bad; }
	if((rc = p_fmt(pcm, hw, 2)) < 0) { printf("fmt rc=%d\n", rc); goto bad; }
	if((rc = p_ch(pcm, hw, 2)) < 0) { printf("ch rc=%d\n", rc); goto bad; }
	if((rc = p_rate(pcm, hw, &rate, &dir)) < 0) { printf("rate rc=%d\n", rc); goto bad; }
	if((rc = p_per(pcm, hw, &per, &dir)) < 0) { printf("per rc=%d\n", rc); goto bad; }
	if((rc = p_buf(pcm, hw, &buf)) < 0) { printf("buf rc=%d\n", rc); goto bad; }
	if((rc = p_params(pcm, hw)) < 0) { printf("params rc=%d\n", rc); goto bad; }
	printf("params ok rate=%u per=%lu buf=%lu\n", rate, per, buf);

	step = 2.0 * 3.14159265358979 * 1000.0 / rate;
	total = (int)(rate * 2.5);
	chunks = total / 512;
	for(int c = 0; c < chunks; c++) {
		for(i = 0; i < 512; i++) {
			phase += step;
			int16_t v = (int16_t)(8000.0 * (phase < 3.14159265358979 ? 1.0 : -1.0));
			/* smooth sine instead: */
			v = (int16_t)(7000.0 * sin(phase));
			chunk[i*2] = v;
			chunk[i*2+1] = v;
		}
		long w = p_writei(pcm, chunk, 512);
		long av = p_avail(pcm);
		if(w < 0) { p_recover(pcm, (int)w, 1); printf("writei err %ld\n", w); }
		else if(w < 512) printf("short writei=%ld avail=%ld\n", w, av);
		if(c % 10 == 0) printf("c=%d writei=%ld avail=%ld\n", c, w, av);
		usleep(22000);
	}
	printf("done playing\n");
	p_close(pcm);
	return 0;
bad:
	if(p_close && pcm) p_close(pcm);
	dlclose(h);
	return 1;
}
