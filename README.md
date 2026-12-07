# Galileo for MPC

![LFO / DCO / HPF page](docs/img/galileo-lfo-dco.png)

A six-voice Juno-style polysynth for the Akai MPC (Live III, Live II, X, One, Force), by **BIG1990**. It has the Juno-6, Juno-60 and
Juno-106 voices of the Ultramaster KR-106 engine, all 256 factory patches, the Juno chorus, arpeggiator and hold, and a BIG1990 delay
and reverb after it. The panel follows [mpc-vst-jn106](https://github.com/sd88me/mpc-vst-jn106)'s realistic JN-106 skin, in blue,
between wood cheeks with the BIG1990 badge.

## What it is

- **Engine**: [Ultramaster KR-106](https://github.com/kayrockscreenprinting/ultramaster_kr106) by Karl LaRocca: IR3109 filter, BA662 VCA,
  MN3009 BBD chorus, and the 106's firmware reimplemented from its CPU disassembly. Vendored unchanged in `src/dsp/` apart from the
  changes listed in `src/VENDORED.md` (taken from sd88me's jn106 port: idle voices skipped, the 106's stepped DCO pitch).
- **Presets**: upstream's 256 patches, as upstream names them (programs 1-128 the Juno-60 bank, 129-256 the Juno-106 bank). A program
  sets the patch; volume, tuning, portamento, bender depths and the arpeggiator are yours and stay as they were.
- **Pages** (the MPC's tabs): LFO / DCO / HPF, FILTER / AMP / ENV (with the chorus), ARP (rate, mode, range, tempo SYNC and division,
  HOLD, TRANSPOSE), PERFORM (tuning, volume, portamento, bender), SETTINGS (VCF oversampling, wavetable or PolyBLEP oscillators,
  ignore velocity, arpeggiator limit, mono retrigger) and FX.
- **FX** (not in the original synth, which has only the chorus): delay (time, feedback, mix) and reverb (room, hall or plate; size,
  decay, mix) from BIG1990's effect chain, after the chorus. Both are off by default, so a patch sounds as the KR-106 plays it.
  A smooth limiter at the end keeps big chords on organs and effect patches from clipping.
- **MIDI**: notes, pitch bend, mod wheel (the bender lever's LFO), sustain pedal (HOLD), and CC 3, 5, 7, 9, 11-13, 70-82 for the
  panel (as the KR-106's own map).

CPU: the KR-106 at 2x VCF oversampling is about 31% of a Force with six voices (jn106's measurement); the Live III is faster. SETTINGS
has a 1x option if you need the headroom. Two things are not checked on a device by me: the aarch64 build's CPU and the hardware
feel of the page layout.

## Install

Copy `BIG1990 - VST - Galileo` into your MPC's `VST2 Plugins` folder. **The Live III needs the aarch64 zip**; armv7 is for the
Force and the older MPCs. The synth appears under Instruments.

## Build

`./build.sh` regenerates the parameter list, the 256 programs and the skin, copies the plugin into a checkout of Akai's
[MPC Plugin SDK](https://github.com/akai-pro) (`MPC_SDK`, default `~/mpc-plugin-builder-sdk`) and runs its `tools/build.py` (armv7 and
aarch64 builds; the SDK fetches the zig toolchain). Python 3 with Pillow and numpy, and g++ for the preset conversion.

- `plugin/src/Galileo.cpp` the plugin: parameters, MIDI, the KR-106 DSP, delay, reverb and limiter.
- `tools/` `gen_params.py` (vst/params.json, the parameter order: append only), `gen_plugin_params.py`, `gen_plugin_presets.py`
  (with `presets.py` and `gen_presets.cpp`, upstream's conversion).
- `skin/` `make_real_skin.py` (jn106's panel drawing, recoloured), `make_galileo_skin.py` (frame, FX page, MPC skin files).

## Licence and credits

**GPL-3.0-or-later**, as the KR-106 engine and its presets. Other BIG1990 plugins are MIT; this one is not, because it contains the
KR-106's code and patches. The source is this repository.

- KR-106: Karl LaRocca and David Mansfield (Ultramaster Group); ROM disassembly by Gordon Pearce (see `UPSTREAM-AUTHORS`).
- The MPC port of the engine, the realistic panel drawing and the stepped-pitch work: sd88me ([mpc-vst-jn106](https://github.com/sd88me/mpc-vst-jn106)).
- Panel font Michroma, wood-cheek badge font Exo 2: SIL OFL (`skin/assets/OFL-Michroma.txt`).
- BIG1990 delay and reverb: `plugin/src/fx_chain.h` (MIT, from MicroKLONE).

"Juno" and "Roland" belong to Roland Corporation; this is not affiliated with or endorsed by them.

## Changelog

- **1.0.1** The Juno chorus's modelled analog hiss and BBD leakage (a swirling stereo static, audible with no key held) is now off by default. New host parameter "Analog Noise" (0-100%) brings it back for hardware realism.
- **1.0.0** First release.
