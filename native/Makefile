# make            build the trainer
# make judge      build the test of the network's value
# make speed      time the rules alone
# make check      play random games with memory and arithmetic checks
# On Linux, `make BLAS=-lopenblas` uses a faster matrix library.
CFLAGS ?= -O3 -march=native -ffast-math
CFLAGS += -std=gnu11 -Wall -Wextra
ifeq ($(shell uname),Darwin)
LIBS = -framework Accelerate
else ifdef BLAS
CFLAGS += -DBLAS
LIBS = $(BLAS)
endif

train: train.c network.c rules.c network.h rules.h cards.h
	$(CC) $(CFLAGS) -o $@ train.c network.c rules.c $(LIBS) -lpthread -lm
judge: judge.c train.c network.c rules.c network.h rules.h cards.h
	$(CC) $(CFLAGS) -o $@ judge.c network.c rules.c $(LIBS) -lpthread -lm
speed: speed.c rules.c rules.h cards.h
	$(CC) $(CFLAGS) -o $@ speed.c rules.c && ./speed
cards.h: cards.py
	python3 -S cards.py
# The address checker does not work on every Mac, so only Linux uses it.
CHECKS = undefined$(if $(filter Linux,$(shell uname)),$(comma)address)
comma = ,
check: speed.c rules.c rules.h cards.h
	$(CC) -O1 -g -std=gnu11 -Wall -Wextra -fsanitize=$(CHECKS) -fno-sanitize-recover=all -o checked speed.c rules.c -lm
	for mix in "0 0" "32 0" "127 6" "127 7" "71 2" "40 4"; do ./checked 4 $$mix || exit 1; done
clean:
	rm -f train judge speed checked
.PHONY: check clean
