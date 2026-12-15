/* stockprobe: mirror the stock app PCM path exactly.
 * open 0x90000 -> hw_params (access RW / S16_LE / stereo / 48000 /
 * period 200 / buffer 1600) -> writei. NO sw_params, NO prepare,
 * NO start, NO mixer. Dump codec regs before and after the run.
 * Dynamic link to vendor libasound.so.2. args: dev rate */
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <stdint.h>

typedef struct _snd_pcm snd_pcm_t;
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
extern long snd_pcm_writei(snd_pcm_t *, const void *, unsigned long);
extern long snd_pcm_avail_update(snd_pcm_t *);
extern int snd_pcm_recover(snd_pcm_t *, int, int);

#define PLAYBACK 0
#define RW 3
#define S16_LE 2
#define NORESAMPLE 0x90000

static void dump_regs(const char *tag)
{
    FILE *f = fopen("/sys/devices/soc/1c23c00.codec/audio_reg_debug/audio_reg", "r");
    if (!f) { fprintf(stderr, "regs[%s]: open fail\n", tag); return; }
    char line[128];
    fprintf(stderr, "--- regs %s ---\n", tag);
    while (fgets(line, sizeof(line), f)) fprintf(stderr, "%s", line);
    fclose(f);
}

int main(int argc, char **argv)
{
    const char *dev = argc > 1 ? argv[1] : "default";
    unsigned rate = argc > 2 ? (unsigned)atoi(argv[2]) : 48000;
    unsigned char hw[1024] __attribute__((aligned(16)));
    snd_pcm_t *pcm = NULL;
    unsigned long per = 200, buf = 1600;
    int dir = 0, rc, k;
    static int16_t tone[200 * 2];
    unsigned long phase = 0;
    const unsigned long step = (48000UL << 32) / 1000;
    long ok = 0, shortw = 0, eagain = 0, epipe = 0, tot = 0;
    long av;

    dump_regs("before");
    rc = snd_pcm_open(&pcm, dev, PLAYBACK, NORESAMPLE);
    fprintf(stderr, "open %s rc=%d\n", dev, rc);
    if (rc < 0) return 1;

    memset(hw, 0, sizeof(hw));
    snd_pcm_hw_params_any(pcm, hw);
    snd_pcm_hw_params_set_access(pcm, hw, RW);
    snd_pcm_hw_params_set_format(pcm, hw, S16_LE);
    snd_pcm_hw_params_set_channels(pcm, hw, 2);
    snd_pcm_hw_params_set_rate_near(pcm, hw, &rate, &dir);
    snd_pcm_hw_params_set_period_size_near(pcm, hw, &per, &dir);
    snd_pcm_hw_params_set_buffer_size_near(pcm, hw, &buf, &dir);
    if ((rc = snd_pcm_hw_params(pcm, hw)) < 0) { fprintf(stderr, "hw_params rc=%d\n", rc); return 1; }
    fprintf(stderr, "params ok rate=%u per=%lu buf=%lu (no sw_params/prepare/start)\n", rate, per, buf);

    for (k = 0; k < 400; k++) {
        unsigned i;
        for (i = 0; i < 200; i++) {
            int32_t v = (phase >> 31) ? 12000 : -12000;
            tone[i*2] = (int16_t)v; tone[i*2+1] = (int16_t)v;
            phase += step;
        }
        long w = snd_pcm_writei(pcm, tone, 200);
        if (w == 200) ok++;
        else if (w == -11) eagain++;
        else if (w == -32) { epipe++; snd_pcm_recover(pcm, (int)w, 0); }
        else if (w >= 0) shortw++;
        else { fprintf(stderr, "fatal w=%ld\n", w); break; }
        tot += (w > 0 ? w : 0);
        av = snd_pcm_avail_update(pcm);
        if (k % 20 == 0)
            fprintf(stderr, "k=%03d w=%ld av=%ld ok=%ld short=%ld eagain=%ld epipe=%ld tot=%ld\n",
                k, w, av, ok, shortw, eagain, epipe, tot);
    }
    fprintf(stderr, "DONE ok=%ld short=%ld eagain=%ld epipe=%ld tot=%ld\n", ok, shortw, eagain, epipe, tot);
    dump_regs("after");
    snd_pcm_close(pcm);
    return 0;
}
