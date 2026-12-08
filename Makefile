CC ?= cc
CFLAGS ?= -O2
UNAME_S := $(shell uname -s)

ifeq ($(UNAME_S),Linux)
TARGET := out/linux/RMNOCASE_surrogate.so
SHARED_FLAGS := -shared
else ifeq ($(UNAME_S),Darwin)
TARGET := out/macos/RMNOCASE_surrogate.dylib
SHARED_FLAGS := -dynamiclib
else
$(error Unsupported platform: $(UNAME_S))
endif

$(TARGET): rmnocase.c rmnocase_unicode.h sqlite3ext.h sqlite3.h
	mkdir -p $(dir $@)
	$(CC) $(CFLAGS) -std=c11 -Wall -Wextra -Werror -fPIC $(SHARED_FLAGS) -o $@ rmnocase.c

.PHONY: clean
clean:
	rm -f -- out/linux/RMNOCASE_surrogate.so \
		out/macos/RMNOCASE_surrogate.dylib out/macos/rmnocase.dylib
