/* atest - can the firmware's libasound be driven from a dynamic musl binary,
   and does the codec actually play? */
#include <stdio.h>
#include <stdlib.h>

typedef struct _snd_pcm snd_pcm_t;
extern int snd_pcm_open(snd_pcm_t **pcm, const char *name, int stream, int mode);
extern int snd_pcm_set_params(snd_pcm_t *pcm, int format, int access, unsigned channels,
                              unsigned rate, int soft_resample, unsigned latency);
extern long snd_pcm_writei(snd_pcm_t *pcm, const void *buf, unsigned long size);
extern int snd_pcm_recover(snd_pcm_t *pcm, int err, int silent);
extern int snd_pcm_drain(snd_pcm_t *pcm);
extern int snd_pcm_close(snd_pcm_t *pcm);
extern const char *snd_strerror(int errnum);

#define PLAYBACK 0
#define FMT_S16_LE 2
#define ACC_RW_INTERLEAVED 3

int main(int argc, char **argv)
{
	const char *dev = argc > 1 ? argv[1] : "default";
	unsigned rate = argc > 2 ? (unsigned)atoi(argv[2]) : 44100;
	snd_pcm_t *pcm = NULL;
	int rc, i, n;
	static short buf[2048];

	rc = snd_pcm_open(&pcm, dev, PLAYBACK, 0);
	printf("open(%s,%u) rc=%d (%s)\n", dev, rate, rc, rc < 0 ? snd_strerror(rc) : "ok");
	if(rc < 0) return 1;
	rc = snd_pcm_set_params(pcm, FMT_S16_LE, ACC_RW_INTERLEAVED, 2, rate, 1, 200000);
	printf("set_params rc=%d (%s)\n", rc, rc < 0 ? snd_strerror(rc) : "ok");
	if(rc < 0) return 1;
	n = (int)rate;
	while(n > 0) {
		int chunk = n > 1024 ? 1024 : n;
		for(i = 0; i < chunk * 2; i++) buf[i] = (short)((i * 137) & 1023);
		rc = (int)snd_pcm_writei(pcm, buf, (unsigned long)chunk);
		if(rc < 0) { printf("writei err %s\n", snd_strerror(rc)); snd_pcm_recover(pcm, rc, 1); }
		n -= chunk;
	}
	snd_pcm_drain(pcm);
	snd_pcm_close(pcm);
	printf("done\n");
	return 0;
}
