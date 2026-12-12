#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <alsa/asoundlib.h>

static long ms_now(void){struct timespec ts;clock_gettime(CLOCK_MONOTONIC,&ts);return ts.tv_sec*1000L+ts.tv_nsec/1000000L;}

static void mixer_dump(void){
  snd_mixer_t*m=NULL; snd_mixer_elem_t*e;
  int rc=snd_mixer_open(&m,0);
  if(rc<0){printf("mixer open FAIL %d\n",rc);return;}
  rc=snd_mixer_attach(m,"hw:0");
  if(rc<0){printf("mixer attach FAIL %d %s\n",rc,snd_strerror(rc));snd_mixer_close(m);return;}
  snd_mixer_selem_register(m,NULL,NULL);
  snd_mixer_load(m);
  printf("--- mixer elements ---\n");
  for(e=snd_mixer_first_elem(m);e;e=snd_mixer_elem_next(e)){
    if(!snd_mixer_selem_is_active(e)) continue;
    const char*n=snd_mixer_selem_get_name(e);
    long mn=0,mx=0,v=0;
    printf("selem=%s pvol=%d cvol=%d",n,snd_mixer_selem_has_playback_volume(e),snd_mixer_selem_has_capture_volume(e));
    if(snd_mixer_selem_has_playback_volume(e)){
      snd_mixer_selem_get_playback_volume_range(e,&mn,&mx);
      snd_mixer_selem_get_playback_volume(e,SND_MIXER_SCHN_FRONT_LEFT,&v);
      int sw=-1; snd_mixer_selem_get_playback_switch(e,SND_MIXER_SCHN_FRONT_LEFT,&sw);
      printf(" range=[%ld..%ld] cur=%ld switch=%d",mn,mx,v,sw);
    }
    printf("\n");
  }
  snd_mixer_close(m);
}

int main(void){
  mixer_dump();
  const char*devs[]={"hw:0,0","plughw:0,0"};
  int rates[]={44100,48000};
  int chunks[]={512,2048,4096,8192,16384};
  short *buf=calloc(16384*2,sizeof(short));
  int i,d,r,c;
  for(i=0;i<16384*2;i++) buf[i]=(short)((i&255)*64-8192);
  for(d=0;d<2;d++) for(r=0;r<2;r++) for(c=0;c<5;c++){
      snd_pcm_t*p=NULL;
      int rc=snd_pcm_open(&p,devs[d],SND_PCM_STREAM_PLAYBACK,0);
      if(rc<0){printf("%s %d open FAIL %d\n",devs[d],rates[r],rc);continue;}
      rc=snd_pcm_set_params(p,SND_PCM_FORMAT_S16_LE,SND_PCM_ACCESS_RW_INTERLEAVED,2,rates[r],1,150000);
      if(rc<0){printf("%s %d params FAIL %d\n",devs[d],rates[r],rc);snd_pcm_close(p);continue;}
      long total=rates[r];
      long t0=ms_now();long done=0;int writes=0,fail=0;
      while(done<total){
        long n=chunks[c]; if(n>total-done) n=total-done;
        snd_pcm_sframes_t w=snd_pcm_writei(p,buf,n);
        if(w<0){ if(snd_pcm_recover(p,w,0)<0){fail++;break;} else continue; }
        done+=w;writes++;
      }
      long dt=ms_now()-t0;
      snd_pcm_drain(p);snd_pcm_close(p);
      printf("%-10s %5d chunk=%5d %4ldms ratio=%.2f writes=%d fail=%d\n",devs[d],rates[r],chunks[c],dt,dt/1000.0,writes,fail);
    }
  printf("done\n");return 0;
}
