/* gblauncher - installed as "app" on the Game Gear Micro CFW.
 * Shows a short boot prompt: press START -> GB/GBC player, otherwise chain to
 * the original SEGA app (app.orig) so normal behaviour is preserved.
 */
#include "gbcommon.h"
#include <sys/wait.h>

static void logline(const char *s)
{
	FILE *f = fopen("/mnt/UDISK/system/gb/log.txt", "a");
	if(!f) return;
	fprintf(f, "launcher: %s\n", s);
	fclose(f);
}

static void exec_sega(void)
{
	execl("/mnt/UDISK/system/app.orig", "app", (char *)NULL);
	logline("exec app.orig failed");
	_exit(0);
}

int main(void)
{
	input_t in;
	int i, wait_s;

	cfg_load();
	wait_s = g_cfg.pause_for_sega;
	if(wait_s < 0) wait_s = 0;

	if(fb_open(&g_fb, "/dev/fb0") != 0) {
		logline("fb fail, go sega");
		exec_sega();
	}
	{
		int mr = fb_set_mode(&g_fb, 256, 238);
		char l[64];
		snprintf(l, sizeof(l), "setmode=%d fb=%dx%d stride=%d bpp=%d",
			 mr, g_fb.w, g_fb.h, g_fb.stride, g_fb.bpp);
		logline(l);
		/* re-open mapping geometry after a possible mode change */
		if(mr == 0) {
			munmap(g_fb.mem, g_fb.maplen);
			close(g_fb.fd);
			g_fb.fd = -1; g_fb.mem = NULL;
			if(fb_open(&g_fb, "/dev/fb0") != 0) { logline("fb reopen fail, go sega"); exec_sega(); }
		}
	}
	input_open(&in, "/dev/input/event0");

	/* if the player is absent, do not delay boot at all */
	if(access("/mnt/UDISK/system/gb/gbapp", X_OK) != 0) {
		logline("no gbapp, go sega");
		exec_sega();
	}

	for(i = wait_s * 4; i >= 0; i--) {
		char cnt[8];
		int j, s = i / 4;
		input_poll(&in);
		input_log(&in, "bootkey");
		if(in.press & (IN_START | IN_A)) {
			logline("start pressed -> gb");
			{
				pid_t pid = fork();
				if(pid == 0) {
					execl("/mnt/UDISK/system/gb/gbapp", "gbapp", (char *)NULL);
					_exit(127);
				}
				if(pid > 0) waitpid(pid, NULL, 0);
			}
			logline("gbapp returned -> sega");
			exec_sega();
		}

		fb_clear(&g_fb, 0x000000);
		text_draw(&g_fb, 16, 60, 3, 0x60D0FF, "GB/GBC");
		text_draw(&g_fb, 16, 90, 2, 0xFFFFFF, "PRESS START");
		text_draw(&g_fb, 16, 110, 2, 0x808080, "FOR GAME BOY");
		snprintf(cnt, sizeof(cnt), "%d", s > 0 ? s : 0);
		text_draw(&g_fb, g_fb.w - 20, 150, 3, 0xFFD040, cnt);
		text_draw(&g_fb, 16, 150, 2, 0x606060, "SEGA IN");
		display_flush(1);
		usleep(250000);
	}

	exec_sega();
	return 0;
}