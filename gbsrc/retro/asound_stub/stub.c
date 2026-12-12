/* Link-time stub for the target's libasound.so.2 (musl, ARMv5).
   Nothing here runs: the stub only carries the SONAME and the symbol names so
   the linker can resolve them; the firmware's own libasound.so.2 is loaded at
   run time. */
#include <stddef.h>

typedef struct _snd_pcm snd_pcm_t;

int snd_pcm_open(snd_pcm_t **pcm, const char *name, int stream, int mode);
int snd_pcm_set_params(snd_pcm_t *pcm, int format, int access, unsigned channels,
                       unsigned rate, int soft_resample, unsigned latency);
long snd_pcm_writei(snd_pcm_t *pcm, const void *buf, unsigned long size);
int snd_pcm_recover(snd_pcm_t *pcm, int err, int silent);
int snd_pcm_drain(snd_pcm_t *pcm);
int snd_pcm_close(snd_pcm_t *pcm);
const char *snd_strerror(int errnum);

int snd_pcm_open(snd_pcm_t **pcm, const char *name, int stream, int mode)
{ (void)pcm; (void)name; (void)stream; (void)mode; return -1; }
int snd_pcm_set_params(snd_pcm_t *pcm, int format, int access, unsigned channels,
                       unsigned rate, int soft_resample, unsigned latency)
{ (void)pcm; (void)format; (void)access; (void)channels; (void)rate;
  (void)soft_resample; (void)latency; return -1; }
long snd_pcm_writei(snd_pcm_t *pcm, const void *buf, unsigned long size)
{ (void)pcm; (void)buf; (void)size; return -1; }
int snd_pcm_recover(snd_pcm_t *pcm, int err, int silent)
{ (void)pcm; (void)err; (void)silent; return -1; }
int snd_pcm_drain(snd_pcm_t *pcm) { (void)pcm; return -1; }
int snd_pcm_close(snd_pcm_t *pcm) { (void)pcm; return -1; }
const char *snd_strerror(int errnum) { (void)errnum; return "stub"; }
