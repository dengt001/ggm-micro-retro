/* Minimal ALSA playback probe: open hw:0,0 48k S16 stereo, feed a 1kHz tone,
 * report open/params rc, avail over time, and writei returns. No fb/input.
 * Built twice: -static (alsa 1.2.11 static lib) and dynamic (vendor 1.1.8 .so).
 */
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <unistd.h>
#include <stdint.h>

typedef struct _snd_pcm snd_pcm_t;
typedef int snd_pcm_format_t;

extern int snd_pcm_open(snd_pcm_t **pcm, const char *name, int stream, int mode);
extern int snd_pcm_close(snd_pcm_t *pcm);
extern int snd_pcm_hw_params_any(snd_pcm_t *pcm, void *params);
extern int snd_pcm_hw_params_set_access(snd_pcm_t *pcm, void *p, int v);
extern int snd_pcm_hw_params_set_format(snd_pcm_t *pcm, void *p, int v);
extern int snd_pcm_hw_params_set_channels(snd_pcm_t *pcm, void *p, int v);
extern int snd_pcm_hw_params_set_rate_near(snd_pcm_t *pcm, void *p, unsigned *r, int *dir);
extern int snd_pcm_hw_params_set_period_size_near(snd_pcm_t *pcm, void *p, unsigned long *v, int *dir);
extern int snd_pcm_hw_params_set_buffer_size_near(snd_pcm_t *pcm, void *p, unsigned long *v, int *dir);
extern int snd_pcm_hw_params(snd_pcm_t *pcm, void *params);
extern int snd_pcm_sw_params_current(snd_pcm_t *pcm, void *sw);
extern int snd_pcm_sw_params_set_start_threshold(snd_pcm_t *pcm, void *sw, unsigned long v);
extern int snd_pcm_sw_params_set_stop_threshold(snd_pcm_t *pcm, void *sw, unsigned long v);
extern int snd_pcm_sw_params_set_avail_min(snd_pcm_t *pcm, void *sw, unsigned long v);
extern int snd_pcm_sw_params(snd_pcm_t *pcm, void *sw);
extern int snd_pcm_prepare(snd_pcm_t *pcm);
extern int snd_pcm_start(snd_pcm_t *pcm);
extern int snd_pcm_writei(snd_pcm_t *pcm, const void *buf, unsigned long size);
extern long snd_pcm_avail_update(snd_pcm_t *pcm);
extern int snd_pcm_drain(snd_pcm_t *pcm);
extern int snd_pcm_recover(snd_pcm_t *pcm, int err, int silent);

#define PLAYBACK 0
#define RW_INTERLEAVED 3
#define S16_LE 2
#define MODE_NORESAMPLE_NOSOFTVOL 0x90000

int main(int argc, char **argv)
{
    const char *dev = argc > 1 ? argv[1] : "hw:0,0";
    snd_pcm_t *pcm = NULL;
    unsigned char hwbuf[1024] __attribute__((aligned(16)));
    unsigned char swbuf[512] __attribute__((aligned(16)));
    unsigned rate = 48000;
    unsigned long per = 200, buf = 1600;
    int dir = 0, rc, k;
    static int16_t tone[200 * 2];
    unsigned long phase = 0;
    const unsigned long step = (48000UL << 32) / 1000;
    long avail;

    fprintf(stderr, "probe: dev=%s rate=%u per=%lu buf=%lu\n", dev, rate, per, buf);

    rc = snd_pcm_open(&pcm, dev, PLAYBACK, MODE_NORESAMPLE_NOSOFTVOL);
    fprintf(stderr, "probe: open rc=%d pcm=%p\n", rc, (void *)pcm);
    if (rc < 0) return 1;

    memset(hwbuf, 0, sizeof(hwbuf));
    if ((rc = snd_pcm_hw_params_any(pcm, hwbuf)) < 0) { fprintf(stderr, "any rc=%d\n", rc); goto out; }
    if ((rc = snd_pcm_hw_params_set_access(pcm, hwbuf, RW_INTERLEAVED)) < 0) { fprintf(stderr, "acc rc=%d\n", rc); goto out; }
    if ((rc = snd_pcm_hw_params_set_format(pcm, hwbuf, S16_LE)) < 0) { fprintf(stderr, "fmt rc=%d\n", rc); goto out; }
    if ((rc = snd_pcm_hw_params_set_channels(pcm, hwbuf, 2)) < 0) { fprintf(stderr, "ch rc=%d\n", rc); goto out; }
    if ((rc = snd_pcm_hw_params_set_rate_near(pcm, hwbuf, &rate, &dir)) < 0) { fprintf(stderr, "rate rc=%d\n", rc); goto out; }
    if ((rc = snd_pcm_hw_params_set_period_size_near(pcm, hwbuf, &per, &dir)) < 0) { fprintf(stderr, "per rc=%d\n", rc); goto out; }
    if ((rc = snd_pcm_hw_params_set_buffer_size_near(pcm, hwbuf, &buf, &dir)) < 0) { fprintf(stderr, "buf rc=%d\n", rc); goto out; }
    if ((rc = snd_pcm_hw_params(pcm, hwbuf)) < 0) { fprintf(stderr, "hw_params rc=%d\n", rc); goto out; }
    fprintf(stderr, "probe: hw_params ok rate=%u per=%lu buf=%lu\n", rate, per, buf);

    memset(swbuf, 0, sizeof(swbuf));
    if ((rc = snd_pcm_sw_params_current(pcm, swbuf)) < 0) { fprintf(stderr, "sw_current rc=%d\n", rc); goto out; }
    snd_pcm_sw_params_set_start_threshold(pcm, swbuf, per);
    snd_pcm_sw_params_set_stop_threshold(pcm, swbuf, buf);
    snd_pcm_sw_params_set_avail_min(pcm, swbuf, per);
    if ((rc = snd_pcm_sw_params(pcm, swbuf)) < 0) { fprintf(stderr, "sw_params rc=%d\n", rc); goto out; }
    if ((rc = snd_pcm_prepare(pcm)) < 0) { fprintf(stderr, "prepare rc=%d\n", rc); goto out; }
    if ((rc = snd_pcm_start(pcm)) < 0) { fprintf(stderr, "start rc=%d\n", rc); }

    for (k = 0; k < 200; k++) {
        unsigned i;
        for (i = 0; i < 200; i++) {
            int32_t v = (phase >> 31) ? 12000 : -12000;
            tone[i * 2] = (int16_t)v;
            tone[i * 2 + 1] = (int16_t)v;
            phase += step;
        }
        rc = snd_pcm_writei(pcm, tone, 200);
        avail = snd_pcm_avail_update(pcm);
        fprintf(stderr, "probe: w#%03d writei=%d avail=%ld\n", k, rc, avail);
        if (rc < 0) {
            if (snd_pcm_recover(pcm, rc, 1) < 0) { fprintf(stderr, "recover failed rc=%d\n", rc); break; }
        }
        usleep((unsigned)(200 * 1000000UL / rate));
        if (k == 10) snd_pcm_drain(pcm);
    }

out:
    if (pcm) snd_pcm_close(pcm);
    fprintf(stderr, "probe: done\n");
    return 0;
}
