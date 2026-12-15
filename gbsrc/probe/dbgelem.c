/* dbgelem: enumerate every mixer element and dump ptr/name/index/switch
 * channels/volume, to see why name matching collapses onto Headphone. */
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
extern int snd_mixer_close(snd_mixer_t *);
extern snd_mixer_elem_t *snd_mixer_first_elem(snd_mixer_t *);
extern snd_mixer_elem_t *snd_mixer_elem_next(snd_mixer_elem_t *);
extern int snd_mixer_selem_id_malloc(snd_mixer_selem_id_t **);
extern void snd_mixer_selem_id_free(snd_mixer_selem_id_t *);
extern void snd_mixer_selem_get_id(snd_mixer_elem_t *, snd_mixer_selem_id_t *);
extern const char *snd_mixer_selem_id_get_name(const snd_mixer_selem_id_t *);
extern unsigned int snd_mixer_selem_id_get_index(const snd_mixer_selem_id_t *);
extern int snd_mixer_selem_has_playback_switch(snd_mixer_elem_t *);
extern int snd_mixer_selem_has_playback_volume(snd_mixer_elem_t *);

int main(void)
{
    snd_mixer_t *mx = NULL;
    snd_mixer_elem_t *e;
    snd_mixer_selem_id_t *id = NULL;
    int n = 0;
    if (snd_mixer_open(&mx, 0) < 0) { printf("open fail\n"); return 1; }
    if (snd_mixer_attach(mx, "hw:0") < 0) { printf("attach fail\n"); return 1; }
    snd_mixer_selem_register(mx, NULL, NULL);
    snd_mixer_load(mx);
    snd_mixer_selem_id_malloc(&id);
    for (e = snd_mixer_first_elem(mx); e; e = snd_mixer_elem_next(e)) {
        const char *nm;
        unsigned int idx;
        snd_mixer_selem_get_id(e, id);
        nm = snd_mixer_selem_id_get_name(id);
        idx = snd_mixer_selem_id_get_index(id);
        printf("[%02d] ptr=%p idx=%u sw=%d vol=%d  name='%s'\n",
            n++, (void*)e, idx,
            snd_mixer_selem_has_playback_switch(e),
            snd_mixer_selem_has_playback_volume(e), nm ? nm : "(null)");
    }
    printf("TOTAL %d\n", n);
    snd_mixer_close(mx);
    return 0;
}
