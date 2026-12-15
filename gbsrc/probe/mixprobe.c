/* mixprobe: open the mixer on hw:0 and list every control: name, type,
 * playback switch state, volume range and current value. Dynamic link to the
 * vendor libasound.so.2 (1.1.8). No fb/input. */
#include <stdio.h>
#include <string.h>
#include <stdint.h>

typedef struct _snd_mixer snd_mixer_t;
typedef struct _snd_mixer_elem snd_mixer_elem_t;
typedef struct _snd_mixer_selem_id snd_mixer_selem_id_t;

extern int snd_mixer_open(snd_mixer_t **, int);
extern int snd_mixer_attach(snd_mixer_t *, const char *);
extern int snd_mixer_selem_register(snd_mixer_t *, void *, void **);
extern int snd_mixer_load(snd_mixer_t *);
extern void snd_mixer_free(snd_mixer_t *);
extern int snd_mixer_close(snd_mixer_t *);
extern snd_mixer_elem_t *snd_mixer_first_elem(snd_mixer_t *);
extern snd_mixer_elem_t *snd_mixer_elem_next(snd_mixer_elem_t *);
extern int snd_mixer_elem_get_type(snd_mixer_elem_t *);
extern int snd_mixer_selem_id_malloc(snd_mixer_selem_id_t **);
extern void snd_mixer_selem_id_free(snd_mixer_selem_id_t *);
extern void snd_mixer_selem_get_id(snd_mixer_elem_t *, snd_mixer_selem_id_t *);
extern const char *snd_mixer_selem_id_get_name(const snd_mixer_selem_id_t *);
extern int snd_mixer_selem_has_playback_switch(snd_mixer_elem_t *);
extern int snd_mixer_selem_get_playback_switch(snd_mixer_elem_t *, int, int *);
extern int snd_mixer_selem_has_playback_volume(snd_mixer_elem_t *);
extern int snd_mixer_selem_get_playback_volume_range(snd_mixer_elem_t *, long *, long *);
extern int snd_mixer_selem_get_playback_volume(snd_mixer_elem_t *, int, long *);

int main(int argc, char **argv)
{
    const char *card = argc > 1 ? argv[1] : "hw:0";
    snd_mixer_t *mx = NULL;
    snd_mixer_elem_t *e;
    snd_mixer_selem_id_t *id = NULL;
    int rc, n = 0;

    if ((rc = snd_mixer_open(&mx, 0)) < 0) { printf("open rc=%d\n", rc); return 1; }
    if ((rc = snd_mixer_attach(mx, card)) < 0) { printf("attach rc=%d\n", rc); return 1; }
    snd_mixer_selem_register(mx, NULL, NULL);
    if ((rc = snd_mixer_load(mx)) < 0) printf("load rc=%d\n", rc);
    snd_mixer_selem_id_malloc(&id);

    for (e = snd_mixer_first_elem(mx); e; e = snd_mixer_elem_next(e)) {
        const char *name;
        int sw = -1, type = snd_mixer_elem_get_type(e);
        long lo = 0, hi = 0, vol = 0;
        snd_mixer_selem_get_id(e, id);
        name = snd_mixer_selem_id_get_name(id);
        if (snd_mixer_selem_has_playback_switch(e))
            snd_mixer_selem_get_playback_switch(e, 0, &sw);
        if (snd_mixer_selem_has_playback_volume(e)) {
            snd_mixer_selem_get_playback_volume_range(e, &lo, &hi);
            snd_mixer_selem_get_playback_volume(e, 0, &vol);
        }
        printf("[%d] type=%d sw=%d vol=%ld[%ld..%ld]  %s\n",
            n++, type, sw, vol, lo, hi, name ? name : "?");
    }
    printf("TOTAL %d controls\n", n);
    snd_mixer_close(mx);
    return 0;
}
