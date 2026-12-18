/* Link-only stub for a dynamic musleabi build. At link time these empty
 * bodies satisfy ld; on the device the NEEDED libasound.so.2 resolves to the
 * vendor alsa-lib 1.1.8 in /usr/lib. Do NOT ship this stub to the device. */
#include <stddef.h>

int snd_pcm_open(void **pcm, const char *name, int stream, int mode) { (void)name;(void)stream;(void)mode; if(pcm)*pcm=0; return 0; }
int snd_pcm_set_params(void *pcm, int fmt, int acc, unsigned ch, unsigned rate, int soft, unsigned lat) { (void)pcm;(void)fmt;(void)acc;(void)ch;(void)rate;(void)soft;(void)lat; return 0; }
int snd_pcm_hw_params_any(void *pcm, void *p) { (void)pcm;(void)p; return 0; }
int snd_pcm_hw_params_set_access(void *pcm, void *p, int a) { (void)pcm;(void)p;(void)a; return 0; }
int snd_pcm_hw_params_set_format(void *pcm, void *p, int f) { (void)pcm;(void)p;(void)f; return 0; }
int snd_pcm_hw_params_set_channels(void *pcm, void *p, unsigned c) { (void)pcm;(void)p;(void)c; return 0; }
int snd_pcm_hw_params_set_rate_near(void *pcm, void *p, unsigned *v, int *d) { (void)pcm;(void)p;(void)v;(void)d; return 0; }
int snd_pcm_hw_params_set_period_size_near(void *pcm, void *p, unsigned long *v, int *d) { (void)pcm;(void)p;(void)v;(void)d; return 0; }
int snd_pcm_hw_params_set_buffer_size_near(void *pcm, void *p, unsigned long *v) { (void)pcm;(void)p;(void)v; return 0; }
int snd_pcm_hw_params(void *pcm, void *p) { (void)pcm;(void)p; return 0; }
int snd_pcm_prepare(void *pcm) { (void)pcm; return 0; }
int snd_pcm_start(void *pcm) { (void)pcm; return 0; }
int snd_pcm_recover(void *pcm, int err, int silent) { (void)pcm;(void)err;(void)silent; return 0; }
long snd_pcm_writei(void *pcm, const void *buf, unsigned long n) { (void)pcm;(void)buf; return (long)n; }
long snd_pcm_avail_update(void *pcm) { (void)pcm; return 0; }
int snd_pcm_delay(void *pcm, long *delayp) { (void)pcm; if(delayp)*delayp=0; return 0; }
int snd_pcm_state(void *pcm) { (void)pcm; return 0; }
int snd_pcm_drain(void *pcm) { (void)pcm; return 0; }
int snd_pcm_close(void *pcm) { (void)pcm; return 0; }
const char *snd_strerror(int e) { (void)e; return "stub"; }

int snd_mixer_open(void **m, int mode) { (void)mode; if(m)*m=0; return 0; }
int snd_mixer_attach(void *m, const char *n) { (void)m;(void)n; return 0; }
int snd_mixer_selem_register(void *m, void *o, void **c) { (void)m;(void)o;(void)c; return 0; }
int snd_mixer_load(void *m) { (void)m; return 0; }
void snd_mixer_free(void *m) { (void)m; }
int snd_mixer_close(void *m) { (void)m; return 0; }
void *snd_mixer_first_elem(void *m) { (void)m; return 0; }
void *snd_mixer_elem_next(void *e) { (void)e; return 0; }
int snd_mixer_elem_get_type(void *e) { (void)e; return 0; }
void snd_mixer_selem_get_id(void *e, void *id) { (void)e;(void)id; }
int snd_mixer_selem_id_malloc(void **p) { if(p)*p=0; return 0; }
void snd_mixer_selem_id_free(void *o) { (void)o; }
const char *snd_mixer_selem_id_get_name(void *o) { (void)o; return ""; }
int snd_mixer_selem_has_playback_volume(void *e) { (void)e; return 0; }
int snd_mixer_selem_has_playback_switch(void *e) { (void)e; return 0; }
int snd_mixer_selem_get_playback_volume_range(void *e, long *lo, long *hi) { (void)e; if(lo)*lo=0; if(hi)*hi=0; return 0; }
int snd_mixer_selem_get_playback_volume(void *e, int ch, long *v) { (void)e;(void)ch; if(v)*v=0; return 0; }
int snd_mixer_selem_set_playback_volume_all(void *e, long v) { (void)e;(void)v; return 0; }
int snd_mixer_selem_get_playback_switch(void *e, int ch, int *v) { (void)e;(void)ch; if(v)*v=0; return 0; }
int snd_mixer_selem_set_playback_switch_all(void *e, int v) { (void)e;(void)v; return 0; }
int snd_mixer_handle_events(void *m) { (void)m; return 0; }

int snd_pcm_sw_params_current(void *pcm, void *sw) { (void)pcm;(void)sw; return 0; }
int snd_pcm_sw_params(void *pcm, void *sw) { (void)pcm;(void)sw; return 0; }
int snd_pcm_sw_params_set_start_threshold(void *pcm, void *sw, unsigned long v) { (void)pcm;(void)sw;(void)v; return 0; }
int snd_pcm_sw_params_set_stop_threshold(void *pcm, void *sw, unsigned long v) { (void)pcm;(void)sw;(void)v; return 0; }
int snd_pcm_sw_params_set_avail_min(void *pcm, void *sw, unsigned long v) { (void)pcm;(void)sw;(void)v; return 0; }
