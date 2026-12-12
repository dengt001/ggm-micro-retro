/* sndprobe: statically link our build/libasound.a (1.2.11), open hw:0,0,
 * apply stock params, feed a 1kHz sine at realtime pace, log state/avail and
 * EAGAIN/EPIPE counts. Determines whether the DMA actually drains.
 * args: dev mode rate prep start */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <stdint.h>
#include <math.h>

typedef struct _pcm pcm_t;
extern int snd_pcm_open(pcm_t **, const char *, int, int);
extern int snd_pcm_hw_params_any(pcm_t *, void *);
extern int snd_pcm_hw_params_set_access(pcm_t *, void *, int);
extern int snd_pcm_hw_params_set_format(pcm_t *, void *, int);
extern int snd_pcm_hw_params_set_channels(pcm_t *, void *, unsigned);
extern int snd_pcm_hw_params_set_rate_near(pcm_t *, void *, unsigned *, int *);
extern int snd_pcm_hw_params_set_period_size_near(pcm_t *, void *, unsigned long *, int *);
extern int snd_pcm_hw_params_set_buffer_size_near(pcm_t *, void *, unsigned long *);
extern int snd_pcm_hw_params(pcm_t *, void *);
extern int snd_pcm_prepare(pcm_t *);
extern int snd_pcm_start(pcm_t *);
extern int snd_pcm_recover(pcm_t *, int, int);
extern long snd_pcm_writei(pcm_t *, const void *, unsigned long);
extern long snd_pcm_avail_update(pcm_t *);
extern int snd_pcm_state(pcm_t *);
extern int snd_pcm_close(pcm_t *);

static const char *statename(int s)
{
	static const char *n[] = {"OPEN","SETUP","PREPARED","RUNNING","XRUN",
		"DRAINING","PAUSED","SUSPENDED","DISCONNECTED"};
	return s >= 0 && s <= 8 ? n[s] : "?";
}

int main(int argc, char **argv)
{
	pcm_t *pcm = NULL;
	unsigned char hwbuf[1024] __attribute__((aligned(16)));
	void *hw = hwbuf;
	unsigned rate = argc > 3 ? (unsigned)atoi(argv[3]) : 48000;
	unsigned long per = 200, buf = 1600;
	int dir = 0, rc, do_prep = 0, do_start = 0, i, c;
	const unsigned CH = 256;
	static int16_t chunk[256 * 2];
	double phase = 0, step;
	long eagain = 0, epipe = 0, ok = 0, written = 0;
	const char *dev = argc > 1 ? argv[1] : "hw:0,0";
	int mode = argc > 2 ? strtol(argv[2], 0, 0) : 0x90000;
	if(argc > 4) do_prep = atoi(argv[4]);
	if(argc > 5) do_start = atoi(argv[5]);

	rc = snd_pcm_open(&pcm, dev, 0, mode);
	printf("open %s mode=0x%x rc=%d state=%s\n", dev, mode, rc, statename(snd_pcm_state(pcm)));
	if(rc < 0) return 1;

	memset(hwbuf, 0, sizeof(hwbuf));
	if((rc = snd_pcm_hw_params_any(pcm, hw)) < 0) { printf("any rc=%d\n", rc); return 1; }
	if((rc = snd_pcm_hw_params_set_access(pcm, hw, 3)) < 0) { printf("acc rc=%d\n", rc); return 1; }
	if((rc = snd_pcm_hw_params_set_format(pcm, hw, 2)) < 0) { printf("fmt rc=%d\n", rc); return 1; }
	if((rc = snd_pcm_hw_params_set_channels(pcm, hw, 2)) < 0) { printf("ch rc=%d\n", rc); return 1; }
	if((rc = snd_pcm_hw_params_set_rate_near(pcm, hw, &rate, &dir)) < 0) { printf("rate rc=%d\n", rc); return 1; }
	if((rc = snd_pcm_hw_params_set_period_size_near(pcm, hw, &per, &dir)) < 0) { printf("per rc=%d\n", rc); return 1; }
	if((rc = snd_pcm_hw_params_set_buffer_size_near(pcm, hw, &buf)) < 0) { printf("buf rc=%d\n", rc); return 1; }
	if((rc = snd_pcm_hw_params(pcm, hw)) < 0) { printf("params rc=%d\n", rc); return 1; }
	printf("params ok rate=%u per=%lu buf=%lu state=%s\n", rate, per, buf, statename(snd_pcm_state(pcm)));

	if(do_prep) { rc = snd_pcm_prepare(pcm); printf("prepare rc=%d state=%s\n", rc, statename(snd_pcm_state(pcm))); }
	if(do_start) { rc = snd_pcm_start(pcm); printf("start rc=%d state=%s\n", rc, statename(snd_pcm_state(pcm))); }

	step = 2.0 * 3.14159265358979 * 1000.0 / rate;
	int chunks = (int)(rate * 2.0 / CH);
	useconds_t pace = (useconds_t)((uint64_t)CH * 1000000ull / rate);
	for(c = 0; c < chunks; c++) {
		for(i = 0; i < (int)CH; i++) {
			phase += step;
			int16_t v = (int16_t)(7000.0 * sin(phase));
			chunk[i*2] = v; chunk[i*2+1] = v;
		}
		long w = snd_pcm_writei(pcm, chunk, CH);
		if(w < 0) {
			if(w == -11) eagain++;
			else if(w == -32) { epipe++; snd_pcm_recover(pcm, (int)w, 0); }
			else { printf("fatal writei=%ld\n", w); break; }
		} else { ok++; written += w; }
		long av = snd_pcm_avail_update(pcm);
		if(c % 10 == 0) printf("c=%-3d w=%-4ld av=%-4ld st=%s ok=%ld eagain=%ld epipe=%ld\n",
			c, w, av, statename(snd_pcm_state(pcm)), ok, eagain, epipe);
		usleep(pace);
	}
	printf("DONE written=%ld ok=%ld eagain=%ld epipe=%ld state=%s\n",
		written, ok, eagain, epipe, statename(snd_pcm_state(pcm)));
	snd_pcm_close(pcm);
	return 0;
}
