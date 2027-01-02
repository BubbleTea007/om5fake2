# Build SUPEROM5.OMX against an external OMKit checkout (read-only)
OMKIT_DIR ?= ../../../omkit
OUT ?= ../../build/ext
VERSION ?= 1.0
BUILD ?= release
TC ?= $(HOME)/opt/mn10300/bin/mn10300-elf-
PYTHON ?= python3

all:
	$(MAKE) -C $(OMKIT_DIR)/src/ext \
		PLATFORM=om5m2/fw1100 \
		EXT=superom5 \
		EXTDIR=$(CURDIR) \
		OUT=$(abspath $(OUT)) \
		VERSION=$(VERSION) \
		BUILD=$(BUILD) \
		TC=$(TC) \
		PYTHON=$(PYTHON)

clean:
	$(MAKE) -C $(OMKIT_DIR)/src/ext \
		PLATFORM=om5m2/fw1100 \
		EXT=superom5 \
		EXTDIR=$(CURDIR) \
		OUT=$(abspath $(OUT)) \
		clean

.PHONY: all clean
