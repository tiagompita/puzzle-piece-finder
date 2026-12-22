/* Emula no Linux a espera do GIL do CPython no Windows (Python/condvar.h, _PyCOND_WAIT_MS): o tempo vem em ms inteiros
 * (us/1000), por isso um intervalo < 1 ms e' uma espera de 0 ms: larga o mutex, volta a toma-lo e diz «passou o tempo». */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <pthread.h>
#include <time.h>
static int (*real)(pthread_cond_t*, pthread_mutex_t*, const struct timespec*);
int pthread_cond_timedwait(pthread_cond_t *c, pthread_mutex_t *m, const struct timespec *t) {
	if (!real) real = dlvsym(RTLD_NEXT, "pthread_cond_timedwait", "GLIBC_2.3.2");
	struct timespec n;
	clock_gettime(CLOCK_MONOTONIC, &n);
	long long us = (t->tv_sec - n.tv_sec) * 1000000LL + (t->tv_nsec - n.tv_nsec) / 1000;
	if (us >= 0 && us < 950) { pthread_mutex_unlock(m); pthread_mutex_lock(m); return ETIMEDOUT; }
	return real(c, m, t);
}
