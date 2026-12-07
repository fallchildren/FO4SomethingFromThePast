# Something from the Past
#
# Data/ contains the canonical, prebuilt plugin. Compile the complete PSL
# directly, archive its PEX/helmet meshes/materials/music in a GNRL BA2, and package
# the approved NativeOverlays JSON/DDS/config LOOSE alongside the ESP and BA2.
# No ESP editing tools or game installation are required to build a release.
#
#   make            compile the PSL and build the release 7z
#   make pex        only compile the PSL
#   make package    compile, verify, and build the release 7z
#   make version    print the version derived from the nearest Git tag
#   make clean      remove build outputs and dist/
#
# Versioning is tag-driven: tag the repository (without a leading "v") to
# produce a release version. Otherwise Git's describe output is used.

SHELL := /bin/bash

NAME    := somethingfromthepast
VERSION ?= $(shell git describe --tags --always --dirty 2>/dev/null | sed 's/^v//' || echo 0.0.0)

F4SE_SCRIPTS ?= third_party/f4se/scripts
HEADERS      ?= $(BUILD)/headers
FLAGS        ?= $(HEADERS)/Institute_Papyrus_Flags.flg
NATIVE_API   := third_party/native-overlays/scripts/Source/NativeOverlays.psc
LOOSE_FILES  := $(shell find Data/NativeOverlays -type f) Data/F4SE/Plugins/NativeOverlays/nightvision_sources.txt Data/F4SE/Plugins/NativeOverlays/steel-environment.dds
PACKED_FILES := Data/Meshes/fcNCR/ReduxHelmetDecals.nif Data/Meshes/fcNCR/ReduxHelmetDecalsF.nif Data/Meshes/fcNCR/ReduxHelmetDecalsGO.nif Data/Sound/FX/fcNCR/courier-recording.wav $(wildcard Data/materials/Armor/NVRL/*.bgsm)
SOURCES      := scripts/fcNCR_HandMeDown.psl scripts/fcNCR_RecordingScene.psl
ESP          := Data/fallchildrens_ncr_armor_redux.esp

BUILD   := build
STAMP   := $(BUILD)/.stamp
TOOLS   := $(BUILD)/toolchain
SCRIPTS := $(BUILD)/scripts
PEX_FILES := $(patsubst scripts/%.psl,$(SCRIPTS)/%.pex,$(SOURCES))
STAGE   := $(BUILD)/package
BA2     := fallchildrens_ncr_armor_redux - Main.ba2
FO4TOOLS_ROOT ?= third_party/fo4tools
PYTHON := PYTHONPATH="$(abspath $(FO4TOOLS_ROOT)):$$PYTHONPATH" python3
DIST    := dist/$(NAME)-$(VERSION).7z

JEZEBEL_VERSION ?= 0.1.0
JEZEBEL ?= $(TOOLS)/jezebel/jezebel

JEZEBEL_ASSET := jezebel-$(JEZEBEL_VERSION)-linux-amd64.tar.gz
JEZEBEL_URL   := https://github.com/fallchildren/jezebel/releases/download/$(JEZEBEL_VERSION)/$(JEZEBEL_ASSET)

.PHONY: all headers pex package version clean test check-overlays

all: package

headers: $(FLAGS)

$(STAMP)/submodules: .gitmodules | $(STAMP)
	git submodule update --init --recursive
	@touch $@

$(STAMP):
	mkdir -p $@

$(NATIVE_API): $(STAMP)/submodules
	@test -f "$@"

$(FLAGS): $(STAMP)/submodules tools/merge_headers.py $(NATIVE_API)
	python3 tools/merge_headers.py $(F4SE_SCRIPTS) $(HEADERS)
	cp "$(NATIVE_API)" "$(HEADERS)/NativeOverlays.psc"

.PHONY: FORCE
FORCE:

pex: $(PEX_FILES)

# Always regenerate both outputs so an old PEX cannot shadow an updated source.
# Packaging byte-compares each archived PEX with its compiler output.
$(PEX_FILES): $(SCRIPTS)/%.pex: scripts/%.psl $(JEZEBEL) $(FLAGS) FORCE
	rm -f $@ $(SCRIPTS)/$*.psc
	mkdir -p $(SCRIPTS)
	$(JEZEBEL) -q -I $(HEADERS) -f $(FLAGS) -o $(SCRIPTS) $<
	test -f $@
	test -f $(SCRIPTS)/$*.psc

test:
	$(PYTHON) -m unittest fo4tools.test_esprefs
	$(PYTHON) -m unittest discover -s tests -p 'test_*.py'

check-overlays: $(STAMP)/submodules
	$(PYTHON) tools/verify_overlays.py Data
	$(PYTHON) tools/verify_visor_materials.py Data

package: test check-overlays pex $(ESP) $(STAMP)/submodules
	rm -rf $(STAGE) $(BUILD)/archive-input
	mkdir -p $(STAGE)/Data $(BUILD)/archive-input/Scripts
	cp $(ESP) $(STAGE)/Data/
	@for file in $(LOOSE_FILES); do install -D -m 644 "$$file" "$(STAGE)/$$file"; done
	$(PYTHON) tools/verify_overlays.py "$(STAGE)/Data"
	cp $(PEX_FILES) $(BUILD)/archive-input/Scripts/
	@for file in $(PACKED_FILES); do install -D -m 644 "$$file" "$(BUILD)/archive-input/$${file#Data/}"; done
	$(PYTHON) -m fo4tools.cli ba2 pack "$(STAGE)/Data/$(BA2)" $(BUILD)/archive-input
	$(PYTHON) tools/verify_archive.py "$(STAGE)/Data/$(BA2)" $(PEX_FILES)
	mkdir -p $(dir $(DIST))
	rm -f $(DIST)
	cd $(STAGE) && 7z a -t7z -mx=9 $(abspath $(DIST)) Data >/dev/null
	7z t $(DIST) >/dev/null
	@echo "created $(DIST)"

$(TOOLS)/jezebel/jezebel:
	@set -eu; \
	tmp=$$(mktemp -d); \
	trap 'rm -rf "$$tmp"' EXIT; \
	echo "downloading Jezebel $(JEZEBEL_VERSION)"; \
	curl -fsSL "$(JEZEBEL_URL)" -o "$$tmp/$(JEZEBEL_ASSET)"; \
	curl -fsSL "$(JEZEBEL_URL).sha256" -o "$$tmp/$(JEZEBEL_ASSET).sha256"; \
	(cd "$$tmp" && sha256sum -c "$(JEZEBEL_ASSET).sha256"); \
	mkdir -p "$(TOOLS)/jezebel"; \
	tar -xzf "$$tmp/$(JEZEBEL_ASSET)" -C "$(TOOLS)/jezebel"; \
	chmod +x "$@"

version:
	@echo $(VERSION)

clean:
	rm -rf $(BUILD) dist
