/* regdump: mmap /dev/mem on the suniv codec physical base and read the full
 * register block 0x00..0x4c. Read-only (no write). Used to capture the two
 * analog mixer regs (DAC_MIXER_CTRL 0x20, ADC_MIXER_CTRL 0x24) that the BSP
 * regmap debug sysfs node does NOT list.
 *
 * Usage: regdump [phys_base]
 *   phys_base default 0x1c23c000
 */
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <fcntl.h>
#include <unistd.h>
#include <sys/mman.h>
#include <errno.h>

struct reg {
    int off;
    const char *name;
};

static const struct reg REGS[] = {
    {0x00, "AC_DAC_DPC"},
    {0x04, "AC_DAC_FIFOC"},
    {0x08, "AC_DAC_FIFOS"},
    {0x0c, "AC_DAC_TXDATA"},
    {0x10, "AC_ADC_FIFOC"},
    {0x14, "AC_ADC_FIFOS"},
    {0x18, "AC_ADC_RXDATA"},
    {0x20, "DAC_MIXER_CTRL"},
    {0x24, "ADC_MIXER_CTRL"},
    {0x28, "ADDA_TUNE"},
    {0x2c, "BIAS_DA16_CAL0"},
    {0x34, "BIAS_DA16_CAL1"},
    {0x40, "AC_DAC_CNT"},
    {0x44, "AC_ADC_CNT"},
    {0x48, "AC_DAC_DG"},
    {0x4c, "AC_ADC_DG"},
};
#define NREGS (sizeof(REGS)/sizeof(REGS[0]))

int main(int argc, char **argv)
{
    unsigned long base = argc > 1 ? strtoul(argv[1], NULL, 16) : 0x1c23c000;
    int fd = open("/dev/mem", O_RDONLY);
    if (fd < 0) { perror("open /dev/mem"); return 1; }

    size_t maplen = 0x1000;
    volatile uint32_t *map = mmap(NULL, maplen, PROT_READ, MAP_SHARED, fd,
                                  base & ~0xfff);
    if (map == MAP_FAILED) { perror("mmap"); close(fd); return 1; }

    volatile uint32_t *codec =
        (volatile uint32_t *)((uintptr_t)map + (base & 0xfff));

    for (size_t i = 0; i < NREGS; i++) {
        uint32_t v = codec[REGS[i].off / 4];
        printf("0x%02x  %-18s 0x%08x\n", REGS[i].off, REGS[i].name, v);
    }

    munmap((void *)map, maplen);
    close(fd);
    return 0;
}
