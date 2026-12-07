// Galileo: a six-voice Juno-style polysynth for the Akai MPC, by BIG1990.
// The voice, filter, chorus, arpeggiator and firmware behaviour are Ultramaster KR-106 by Karl LaRocca (src/dsp/, GPL-3.0),
// taken from the mpc-vst-jn106 port (sd88me). This file is the MPC plugin around them; it redoes what the KR-106's own
// processor does around the DSP: it pushes every parameter in with SetParam(), decodes MIDI, and applies the master volume.
//
// SPDX-License-Identifier: GPL-3.0-or-later
#define KR106_SKIP_IDLE_VOICES 1   // idle voices are skipped: CPU on the MPC (as in mpc-vst-jn106)
#include "mpc_plugin.h"
#include <string>
#include <cmath>
#include <cstring>
#include "kr106/KR106_DSP.h"
#include "fx_chain.h"
#include "big_modfx.h"   // BusLimiter only

using mpc::floatParam; using mpc::choiceParam; using mpc::boolParam; using mpc::logParam;
namespace {

// The DSP's own parameter numbers (KR106_DSP_SetParam.h's enum, PluginProcessor.h's EParams).
enum {
    kBenderDco = 0, kBenderVcf, kArpRate, kLfoRate, kLfoDelay,
    kDcoLfo, kDcoPwm, kDcoSub, kDcoNoise, kHpfFreq,
    kVcfFreq, kVcfRes, kVcfEnv, kVcfLfo, kVcfKbd,
    kVcaLevel, kEnvA, kEnvD, kEnvS, kEnvR,
    kTranspose, kHold, kArpeggio, kDcoPulse, kDcoSaw, kDcoSubSw,
    kChorusOff, kChorusI, kChorusII,
    kOctTranspose, kArpMode, kArpRange, kLfoMode, kPwmMode,
    kVcfEnvInv, kVcaMode,
    kBender, kTuning, kPower,
    kPortaMode, kPortaRate,
    kTransposeOffset, kBenderLfo,
    kAdsrMode,
    kMasterVol,
    kNumDsp,
    // settings the processor keeps outside the DSP's SetParam
    kSetVoices = 100, kSetOversample, kSetIgnoreVel, kSetArpLimitKbd, kSetMonoRetrig, kSetOscMode,
    kSetChorusOff, kSetArpSync, kSetArpDiv,
};

#include "params.inc"   // GAL_ADD_PARAMS and kDspIds[], in host parameter order
constexpr int kNumParams = (int)(sizeof(kDspIds) / sizeof(kDspIds[0]));   // the KR-106 parameters; the host list adds Galileo's delay and reverb after them
constexpr int kFx = kNumParams;

// MIDI CC -> parameter key, as the synth's own table for the parameters exposed here.
struct CcMap { int cc; const char* key; };
const CcMap kCc[] = {
    {3, "dco_lfo"}, {5, "porta_rate"}, {7, "master_vol"}, {9, "dco_sub"}, {11, "vca_level"}, {12, "hpf"}, {13, "dco_noise"},
    {70, "env_s"}, {71, "vcf_res"}, {72, "env_r"}, {73, "env_a"}, {74, "vcf_freq"}, {75, "env_d"}, {76, "vcf_env"},
    {77, "vcf_lfo"}, {78, "vcf_kbd"}, {79, "dco_pwm"}, {80, "lfo_rate"}, {81, "lfo_delay"}, {82, "arp_rate"},
};

class Galileo : public mpc::Plugin
{
public:
    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo i;
        i.name = "Galileo";
        i.vendor = "BIG1990";
        i.uniqueId = MPC_FOURCC('G','a','l','1');
        i.version = 1000;
        i.isInstrument = true;
        i.numInputs = 0;
        i.numOutputs = 2;
        return i;
    }

    Galileo() : mpc::Plugin(makeInfo()), dsp_(6)
    {
        GAL_ADD_PARAMS
        for (int i = 0; i < kNumParams; i++) cache_[i] = -1e9f;
        ch_[0] = lbuf_; ch_[1] = rbuf_;
        dsp_.Reset(44100.0, 128);
        dsp_.SetDriftAmount(0.25f);
        #include "presets.inc"
    }

    void prepare(double sr, int) override
    {
        dsp_.Reset(sr, 128);
        dsp_.SetDriftAmount(0.25f);
        for (int i = 0; i < kNumParams; i++) cache_[i] = -1e9f;   // push everything again
        pushParams();
        fx_.prepare(sr);
        lim_.prepare(sr, 0.9f);
        dsp_.mMasterVolSmooth = dsp_.mMasterVol;
        dsp_.mVcaLevelSmooth = dsp_.mVcaLevel;
    }

    void reset() override { dsp_.AllNotesOff(); fx_.reset(); lim_.reset(); }

    void process(mpc::ProcessContext& ctx) override
    {
        pushParams();
        const mpc::Transport& t = ctx.transport;
        hostOk_ = t.tempoValid && t.bpm > 0 && t.ppqValid && t.ppqPos >= 0;
        kr106::Arpeggiator& a = dsp_.mArp;
        a.mSyncToHost = arpSync_ && hostOk_;
        if (hostOk_) { a.mHostBPM = t.bpm; a.mHostBeatPos = t.ppqPos; a.mHostPlaying = t.playing; }

        int pos = 0, ev = 0;
        float* out0 = ctx.outputs[0];
        float* out1 = ctx.numOutputs > 1 ? ctx.outputs[1] : ctx.outputs[0];
        while (pos < ctx.numFrames)
        {
            int n = std::min(128, ctx.numFrames - pos);
            // events inside this chunk; a chunk ends where the next event is
            while (ev < ctx.numMidiEvents && ctx.midi[ev].sampleOffset <= pos) handleMidi(ctx.midi[ev++]);
            if (ev < ctx.numMidiEvents) n = std::min(n, std::max(1, ctx.midi[ev].sampleOffset - pos));
            dsp_.mMasterVol = masterVol_;
            { const float ns = get(kFx + 9) * 0.01f; dsp_.mNoiseFloorMul = ns; dsp_.mChorus.SetNoiseScale(ns); }
            dsp_.ProcessBlock(nullptr, ch_, 2, n);
            for (int i = 0; i < n; i++) { out0[pos + i] = ch_[0][i]; out1[pos + i] = ch_[1][i]; }
            pos += n;
        }
        // BIG1990 delay and reverb after the synth (the Juno's own chorus is inside the DSP)
        big::FxParams fp;
        fp.dlOn = get(kFx + 0) > 0.5f; fp.dlTimeMs = get(kFx + 1); fp.dlFb = get(kFx + 2) * 0.01f; fp.dlMix = get(kFx + 3) * 0.01f;
        fp.rvOn = get(kFx + 4) > 0.5f; fp.rvType = (int)lroundf(get(kFx + 5)); fp.rvSize = get(kFx + 6) * 0.01f;
        fp.rvDecay = get(kFx + 7); fp.rvMix = get(kFx + 8) * 0.01f;
        if (ctx.numOutputs > 1) fx_.process(out0, out1, ctx.numFrames, t.tempoValid ? t.bpm : 120.0, fp);
        // some patches (organs, percussion, FX) peak well above full scale with a chord: a smooth limiter, then a hard guard
        for (int i = 0; i < ctx.numFrames; i++)
        {
            float l = out0[i], r = ctx.numOutputs > 1 ? out1[i] : l;
            lim_.process(l, r);
            out0[i] = std::fmax(-1.0f, std::fmin(1.0f, l));
            if (ctx.numOutputs > 1) out1[i] = std::fmax(-1.0f, std::fmin(1.0f, r));
        }
    }

private:
    int find(const char* key) const
    {
        for (int i = 0; i < numParams(); i++) if (!std::strcmp(param(i).id.c_str(), key)) return i;
        return -1;
    }

    // Moves every host parameter that changed into the DSP (audio thread, once per block).
    void pushParams()
    {
        for (int i = 0; i < kNumParams; i++)
        {
            float v = get(i);
            if (v == cache_[i]) continue;
            cache_[i] = v;
            apply(i, v);
        }
        if (chorusOffId_ < 0) chorusOffId_ = find("chorus_off");
    }

    void apply(int i, float v)
    {
        int id = kDspIds[i];
        switch (id)
        {
        case kMasterVol: masterVol_ = v * v; dsp_.mMasterVol = masterVol_; break;
        case kSetOversample: { int o = (int)lroundf(v); dsp_.SetOversample(1 << (o < 0 ? 0 : o > 1 ? 1 : o)); break; }
        case kSetIgnoreVel: dsp_.mIgnoreVelocity = v > 0.5f; break;
        case kSetArpLimitKbd: dsp_.mArp.mLimitToKeyboard = v > 0.5f; break;
        case kSetArpSync: arpSync_ = v > 0.5f; dsp_.mArp.mSyncToHost = arpSync_ && hostOk_; break;
        case kSetArpDiv: { int d = (int)lroundf(v); dsp_.mArp.mDivision = d < 0 ? 0 : d > 8 ? 8 : d; break; }
        case kSetMonoRetrig: dsp_.mMonoRetrigger = v > 0.5f; break;
        case kSetOscMode: { int m = (int)lroundf(v); dsp_.ForEachVoice([m](kr106::Voice<float>& vo) { vo.mOscMode = m; }); break; }
        case kSetChorusOff:
            if (v > 0.5f)   // the OFF key: both chorus keys up, then the key itself springs back
            {
                for (const char* k : {"chorus_i", "chorus_ii"})
                {
                    int j = find(k);
                    if (j >= 0 && get(j) > 0.5f) { set(j, 0.0f); cache_[j] = 0.0f; dsp_.SetParam(kDspIds[j], 0.0f); }
                }
                set(i, 0.0f);
                cache_[i] = 0.0f;
                requestDisplayUpdate();
            }
            break;
        case kTranspose: transposeMode_ = v > 0.5f; dsp_.SetParam(id, v); break;
        default: dsp_.SetParam(id, v); break;
        }
    }

    void ccSet(const char* key, int cv)
    {
        int i = find(key);
        if (i < 0) return;
        float v;
        if (!std::strcmp(key, "hpf")) v = (float)(cv / 32 > 3 ? 3 : cv / 32);
        else if (!std::strcmp(key, "dco_pwm")) v = cv > 105 ? 1.f : cv / 105.f;   // the 106's PWM slider stops at byte 105
        else v = cv / 127.f;
        if (v == get(i)) return;
        set(i, v);
        cache_[i] = v;
        apply(i, v);
        requestDisplayUpdate();
    }

    void handleMidi(const mpc::MidiEvent& e)
    {
        if (e.size < 2) return;
        int st = e.status(), d1 = e.data[1], d2 = e.size > 2 ? e.data[2] : 0;
        if (e.isNoteOn())
        {
            if (transposeMode_) dsp_.SetKeyTranspose(d1 - 60);   // TRANS held: the key names the transposition
            else dsp_.NoteOn(d1, d2);
        }
        else if (e.isNoteOff()) dsp_.NoteOff(d1);
        else if (st == 0xE0) dsp_.SetParam(kBender, ((d1 | (d2 << 7)) - 8192) / 8192.0);
        else if (st == 0xB0)
        {
            if (d1 == 120 || d1 == 123) dsp_.AllNotesOff();
            else if (d1 == 64)   // sustain pedal = HOLD
            {
                int i = find("hold");
                float v = d2 >= 64 ? 1.f : 0.f;
                if (i >= 0 && v != get(i)) { set(i, v); cache_[i] = v; apply(i, v); requestDisplayUpdate(); }
            }
            else if (d1 == 1) dsp_.ControlChange(1, d2 / 127.f);   // mod wheel = the bender lever's LFO trigger
            else for (const auto& c : kCc) if (c.cc == d1) { ccSet(c.key, d2); break; }
        }
    }

    KR106DSP<float> dsp_;
    big::FxChain fx_;
    big::BusLimiter lim_;
    float cache_[kNumParams];
    float masterVol_ = 0.09f;
    bool transposeMode_ = false, arpSync_ = false, hostOk_ = false;
    int chorusOffId_ = -1;
    float* ch_[2];
    float lbuf_[128], rbuf_[128];
};

}  // namespace

MPC_PLUGIN_ENTRY(Galileo)
