/* biasprobe: test whether the BSP sunxi-internal-codec DAPM powers the
 * output legs once a PCM stream is truly RUNNING (start triggered), versus
 * the earlier probes that only wrotei without prepare/start.
 *
 * Phases, each dumping: PCM state (/proc/asound/card0/pcmC0D0p/status),
 * DAPM bias_level, codec regs, and a short mixprobe-style key control set.
 *   1. before open
 *   2. after hw_params
 *   3. after sw_params + prepare
 *   4. after explicit START, while continuously filling tone (~6s)
 *   5. after stop/close
 *
 * Dynamic link to vendor libasound.so.2. No fb/input. args: dev rate */
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <unistd.h>
#include <stdint.h>

typedef struct _snd_pcm snd_pcm_t;
typedef struct _snd_mixer snd_mixer_t;
typedef struct _snd_mixer_elem snd_mixer_elem_t;
typedef struct _snd_mixer_selem_id snd_mixer_selem_id_t;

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
extern long snd_pcm_avail_update(snd_pcm_t *);
extern int snd_pcm_recover(snd_pcm_t *, int, int);

extern int snd_mixer_open(snd_mixer_t **, int);
extern int snd_mixer_attach(snd_mixer_t *, const char *);
extern int snd_mixer_selem_register(snd_mixer_t *, void *, void **);
extern int snd_mixer_load(snd_mixer_t *);
extern void snd_mixer_free(snd_mixer_t *);
extern int snd_mixer_close(snd_mixer_t *);
extern snd_mixer_elem_t *snd_mixer_first_elem(snd_mixer_t *);
extern snd_mixer_elem_t *snd_mixer_elem_next(snd_mixer_elem_t *);
extern int snd_mixer_selem_id_malloc(snd_mixer_selem_id_t **);
extern void snd_mixer_selem_id_free(snd_mixer_selem_id_t *);
extern void snd_mixer_selem_get_id(snd_mixer_elem_t *, snd_mixer_selem_id_t *);
extern const char *snd_mixer_selem_id_get_name(const snd_mixer_selem_id_t *);
extern int snd_mixer_selem_has_playback_switch(snd_mixer_elem_t *);
extern int snd_mixer_selem_get_playback_switch(snd_mixer_elem_t *, int, int *);
extern int snd_mixer_selem_has_playback_volume(snd_mixer_elem_t *);
extern int snd_mixer_selem_get_playback_volume(snd_mixer_elem_t *, int, long *);

#define PLAYBACK 0
#define RW 3
#define S16_LE 2
#define NORESAMPLE 0x90000

static void cat_file(const char *path, const char *tag)
{
    FILE *f = fopen(path, "r");
    if (!f) { fprintf(stderr, "[%s] %s: open fail\n", tag, path); return; }
    char line[160];
    fprintf(stderr, "--- %s %s ---\n", tag, path);
    while (fgets(line, sizeof(line), f)) fprintf(stderr, "%s", line);
    fclose(f);
}

static void dump_state(const char *tag)
{
    cat_file("/proc/asound/card0/pcmC0D0p/status", tag);
    cat_file("/sys/kernel/debug/asoc/audiocodec/1c23c00.codec/dapm/bias_level", tag);
    cat_file("/sys/kernel/debug/asoc/audiocodec/dapm/bias_level", tag);
    cat_file("/sys/devices/soc/1c23c00.codec/audio_reg_debug/audio_reg", tag);
}

/* print key output-leg controls only: speaker / mux / dac channel / mixer / hp */
static void dump_mixer(const char *tag)
{
    snd_mixer_t *mx = NULL;
    snd_mixer_elem_t *e;
    snd_mixer_selem_id_t *id = NULL;
    if (snd_mixer_open(&mx, 0) < 0) { fprintf(stderr, "[%s] mixer open fail\n", tag); return; }
    if (snd_mixer_attach(mx, "hw:0") < 0) { snd_mixer_close(mx); return; }
    snd_mixer_selem_register(mx, NULL, NULL);
    snd_mixer_load(mx);
    snd_mixer_selem_id_malloc(&id);
    fprintf(stderr, "--- mixer %s ---\n", tag);
    for (e = snd_mixer_first_elem(mx); e; e = snd_mixer_elem_next(e)) {
        const char *n; int sw = -1; long v = 0;
        snd_mixer_selem_get_id(e, id);
        n = snd_mixer_selem_id_get_name(id);
        if (!n) continue;
        if (!strstr(n, "Speaker") && !strstr(n, "Mux") && !strstr(n, "chan") &&
            !strstr(n, "channel") && !strstr(n, "analog") && !strstr(n, "mute") &&
            !strstr(n, "head phone") && !strstr(n, "Headphone") && !strstr(n, "dac") &&
            !strstr(n, "hpout") && !strstr(n, "source")) continue;
        if (snd_mixer_selem_has_playback_switch(e))
            snd_mixer_selem_get_playback_switch(e, 0, &sw);
        if (snd_mixer_selem_has_playback_volume(e))
            snd_mixer_selem_get_playback_volume(e, 0, &v);
        fprintf(stderr, "  sw=%d vol=%ld  %s\n", sw, v, n);
    }
    snd_mixer_selem_id_free(id);
    snd_mixer_close(mx);
}

int main(int argc, char **argv)
{
    const char *dev = argc > 1 ? argv[1] : "hw:0,0";
    unsigned rate = argc > 2 ? (unsigned)atoi(argv[2]) : 48000;
    unsigned char hw[1024] __attribute__((aligned(16)));
    unsigned char swb[512] __attribute__((aligned(16)));
    snd_pcm_t *pcm = NULL;
    unsigned long per = 200, buf = 1600;
    int dir = 0, rc, k;
    static int16_t tone[200 * 2];
    unsigned long phase = 0;
    const unsigned long step = (48000UL << 32) / 1000;
    long ok = 0, shortw = 0, eagain = 0, epipe = 0, tot = 0;

    dump_state("1-before-open");
    dump_mixer("1-before-open");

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
    fprintf(stderr, "hw_params ok rate=%u per=%lu buf=%lu\n", rate, per, buf);
    dump_state("2-after-hwparams");

    memset(swb, 0, sizeof(swb));
    snd_pcm_sw_params_current(pcm, swb);
    snd_pcm_sw_params_set_start_threshold(pcm, swb, per);
    snd_pcm_sw_params_set_stop_threshold(pcm, swb, buf);
    snd_pcm_sw_params_set_avail_min(pcm, swb, per);
    if ((rc = snd_pcm_sw_params(pcm, swb)) < 0) { fprintf(stderr, "sw_params rc=%d\n", rc); return 1; }
    if ((rc = snd_pcm_prepare(pcm)) < 0) { fprintf(stderr, "prepare rc=%d\n", rc); return 1; }
    dump_state("3-after-prepare");

    if ((rc = snd_pcm_start(pcm)) < 0) { fprintf(stderr, "start rc=%d\n", rc); }
    else fprintf(stderr, "start ok\n");
    dump_state("4-after-start");
    dump_mixer("4-after-start");

    for (k = 0; k < 300; k++) {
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
        if (k == 60 || k == 180) {
            fprintf(stderr, "--- mid k=%d ---\n", k);
            dump_state("4-mid");
        }
    }
    fprintf(stderr, "DONE ok=%ld short=%ld eagain=%ld epipe=%ld tot=%ld\n", ok, shortw, eagain, epipe, tot);

    dump_state("5-after-close");
    dump_mixer("5-after-close");
    snd_pcm_close(pcm);
    return 0;
}
