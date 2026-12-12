/* dispbrute: probe the /dev/disp ioctl command space with a zeroed argument. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <fcntl.h>
#include <errno.h>
#include <sys/ioctl.h>

int main(int argc, char **argv)
{
	int fd, lo = 0, hi = 0x7f, i;
	unsigned char buf[256];

	fd = open("/dev/disp", O_RDWR);
	if(fd < 0) { printf("open /dev/disp failed errno=%d\n", errno); return 1; }
	printf("disp fd=%d\n", fd);
	if(argc > 2) { lo = (int)strtol(argv[1], 0, 0); hi = (int)strtol(argv[2], 0, 0); }
	for(i = lo; i <= hi; i++) {
		int rc;
		memset(buf, 0, sizeof(buf));
		errno = 0;
		rc = ioctl(fd, i, buf);
		if(rc >= 0 || errno != EINVAL)
			printf("cmd %#04x rc=%d errno=%d\n", i, rc, errno);
		fflush(stdout);
	}
	printf("done\n");
	return 0;
}
