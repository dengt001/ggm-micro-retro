/* x86 link-only stub for headless local rendering tests.
 * Satisfies the libretro core symbols retroapp.c references so the host can be
 * built with the host gcc (no cross toolchain, no real core). The --pattern
 * geometry self-test never calls these; they exist for the linker.
 * Not shipped to the device. */
#include <stddef.h>
#include <stdbool.h>
#include <libretro.h>

void retro_set_environment(retro_environment_t cb) { (void)cb; }
void retro_set_video_refresh(retro_video_refresh_t cb) { (void)cb; }
void retro_set_audio_sample(retro_audio_sample_t cb) { (void)cb; }
void retro_set_audio_sample_batch(retro_audio_sample_batch_t cb) { (void)cb; }
void retro_set_input_poll(retro_input_poll_t cb) { (void)cb; }
void retro_set_input_state(retro_input_state_t cb) { (void)cb; }

void retro_init(void) {}
void retro_deinit(void) {}
bool retro_load_game(const struct retro_game_info *game) { (void)game; return true; }
void retro_unload_game(void) {}
void retro_run(void) {}

void retro_get_system_av_info(struct retro_system_av_info *info) {
	if(info) { info->geometry.base_width = 160; info->geometry.base_height = 144; }
}

void *retro_get_memory_data(unsigned id) { (void)id; return 0; }
size_t retro_get_memory_size(unsigned id) { (void)id; return 0; }
