#include <stdio.h>
#include <unistd.h>
#include <fcntl.h>
#include <sys/ioctl.h>
int main(void)
{
	int fd = open("/dev/null", O_RDWR);
	char buf[32];
	memset(buf, 0xAB, sizeof(buf));
	ioctl(fd, 0x1234, buf);
	write(fd, "hello", 5);
	sleep(1);
	return 0;
}
