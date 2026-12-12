#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <alsa/asoundlib.h>

static long ms_now(void){struct timespec ts;clock_gettime(CLOCK_MONOTONIC,&ts);return ts.tv_sec*1000L+ts.tv_nsec/1000000L;}

int main(void){
  const char*devs[]={"hw:0,0","plughw:0,0","default"};
  int rates[]={32768,44100,48000,22050};
  short *buf=calloc(2048*2,sizeof(short));
  int i;
  for(i=0;i<2048*2;i++) buf[i]=(short)((i&255)*64-8192);
  int d,r;
  for(d=0;d<3;d++){
    for(r=0;r<4;r++){
      snd_pcm_t*p=NULL;
      int rc=snd_pcm_open(&p,devs[d],SND_PCM_STREAM_PLAYBACK,0);
      if(rc<0){printf("%-10s %5d open FAIL %d %s\n",devs[d],rates[r],rc,snd_strerror(rc));continue;}
      rc=snd_pcm_set_params(p,SND_PCM_FORMAT_S16_LE,SND_PCM_ACCESS_RW_INTERLEAVED,2,rates[r],1,120000);
      if(rc<0){printf("%-10s %5d params FAIL %d %s\n",devs[d],rates[r],rc,snd_strerror(rc));snd_pcm_close(p);continue;}
      long t0=ms_now();int frames=64;int ok=0,fail=0;
      for(i=0;i<frames;i++){
        snd_pcm_sframes_t w=snd_pcm_writei(p,buf,512);
        if(w<0){ if(snd_pcm_recover(p,w,0)<0) fail++; else { w=snd_pcm_writei(p,buf,512); if(w<0) fail++; else ok++; } }
        else ok++;
      }
      long dt=ms_now()-t0;
      snd_pcm_drain(p);snd_pcm_close(p);
      printf("%-10s %5d OK ok=%d fail=%d %ldms (audio=%.0fms) ratio=%.2f\n",
             devs[d],rates[r],ok,fail,dt,(double)frames*512*1000.0/rates[r],dt/((double)frames*512*1000.0/rates[r]));
    }
  }
  printf("done\n");return 0;
}
