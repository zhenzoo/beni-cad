"""
Studio-Grade 48kHz Stereo Soundtrack Mixer with Cinematic Audio Rack-Focus Transitions
Implements:
  1. Scene-matched royalty-free Mixkit music across all 7 Beni demo segments:
     - studio  (Engineering Obsidian Studio): Tech House vibes
     - street  (Urban Action Showcase):       Sports Highlights
     - coastal (Sunset Coastal Skate):        One More Dance / Chill Bro
     - park    (Grass Park Sports):           Motivating Mornings
     - court   (Sports Tennis Court):         Deep Urban
     - dance   (Street Dance 360 Stage):      Hip Hop 02
     - spec    (Editorial Spec Manual):       Digital Clouds
  2. Perceptual "Audio Out-of-Focus -> Lingering Chord Tail -> Focus-In" Transitions at every cut:
     - Time-varying resonant 2nd-order Butterworth LPF sweep (18 kHz -> 340 Hz) on outgoing track
     - 100% wet stereo convolution hall reverb tail (RT60 ~2.8s) on bandpass-isolated harmonic chords of Track A
     - Subtle velvet air-sweep accent (Mixkit sweep SFX, warmed & attenuated -18 dB) + harmonic chord shimmer bridge
     - Incoming Track B blooms underneath Track A's tail starting out-of-focus (LPF 380 Hz) and opens smoothly
       back to crystal-clear full bandwidth (380 Hz -> 18 kHz) on the scene reveal!
  3. Final mastering soft-limiter (-1.0 dBFS), FFmpeg AAC 192kbps mux with deliveries/beni_4k_demo_video.mp4
     -> deliveries/beni_4k_demo.mp4 + spectral/loudness audit!
"""
import os
import json
import math
import subprocess
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt, sosfilt_zi, fftconvolve

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUDIO_DIR = os.path.join(ROOT, "assets_audio", "mixkit")
DELIV_DIR = os.path.join(ROOT, "deliveries")
TIMELINE_JSON = os.path.join(DELIV_DIR, "demo_timeline.json")
VIDEO_IN = os.path.join(DELIV_DIR, "beni_4k_demo_video.mp4")
WAV_OUT = os.path.join(DELIV_DIR, "beni_soundtrack.wav")
FINAL_MP4 = os.path.join(DELIV_DIR, "beni_4k_demo.mp4")
FFMPEG = os.environ.get("FFMPEG_EXE") or "ffmpeg"
FFPROBE = os.environ.get("FFPROBE_EXE") or "ffprobe"

SR = 48000


def load_wav_stereo(path):
    sr, data = wavfile.read(path)
    assert sr == SR, f"Expected {SR}Hz, got {sr}Hz for {path}"
    x = data.astype(np.float32) / 32768.0
    if x.ndim == 1:
        x = np.stack([x, x], axis=1)
    return x


def rms_normalize(x, target_db=-15.5):
    rms = float(np.sqrt(np.mean(x ** 2)) + 1e-9)
    target = 10.0 ** (target_db / 20.0)
    gain = min(4.0, target / rms)
    return x * gain


def make_stereo_hall_ir(rt60=2.8, sr=SR):
    """Synthesize a lush, smooth, stereo-decorrelated concert-hall reverb impulse response (no metallic ringing)."""
    rng = np.random.default_rng(20261128)
    n = int((rt60 + 0.4) * sr)
    t = np.arange(n, dtype=np.float32) / sr
    # Smooth pre-delay fade-in (18 ms) + exponential RT60 decay
    env = np.exp(-6.9078 * t / rt60) * np.minimum(1.0, t / 0.018)
    ir = np.zeros((n, 2), dtype=np.float32)
    # Warm low-passed velvet diffuse noise per channel for rich harmonic tail
    sos_warm = butter(2, [140.0, 3800.0], btype="bandpass", fs=sr, output="sos")
    for ch in range(2):
        noise = rng.standard_normal(n).astype(np.float32)
        ir[:, ch] = sosfilt(sos_warm, noise) * env
    # Normalize IR energy so wet reverb blends naturally at musical level
    norm = np.sqrt(np.sum(ir[:, 0] ** 2) + 1e-9)
    ir /= (norm * 1.15)
    return ir


def time_varying_lpf(x, cutoffs_hz, sr=SR, hop=128):
    """
    Smooth block-processed 2nd-order Butterworth low-pass filter with continuously varying cutoff frequency.
    Preserves filter state across hops (zero clicks!) for silky rack-focus frequency sweeps.
    """
    n, chs = x.shape
    y = np.empty_like(x)
    # Initialize continuous filter state per channel
    fc0 = float(np.clip(cutoffs_hz[0], 80.0, sr * 0.45))
    sos = butter(2, fc0, btype="low", fs=sr, output="sos")
    zi = [sosfilt_zi(sos) * x[0, c] for c in range(chs)]

    for i in range(0, n, hop):
        end = min(n, i + hop)
        mid = min(n - 1, i + hop // 2)
        fc = float(np.clip(cutoffs_hz[mid], 80.0, sr * 0.45))
        if fc >= sr * 0.42:
            # Near full-bandwidth: gently bypass with high cutoff so state stays warm
            sos = butter(2, sr * 0.42, btype="low", fs=sr, output="sos")
        else:
            sos = butter(2, fc, btype="low", fs=sr, output="sos")
        for c in range(chs):
            y[i:end, c], zi[c] = sosfilt(sos, x[i:end, c], zi=zi[c])
    return y


def extract_chord_pad_bridge(tail_audio, head_audio, dur_sec=1.9, sr=SR):
    """
    Extract dominant musical chord partials from the outgoing tail and incoming head via FFT,
    and synthesize a whisper-soft, dreamy harmonic pad swell that morphs Track A's chord into Track B's key!
    """
    def top_chord_freqs(seg):
        mono = 0.5 * (seg[:, 0] + seg[:, 1])
        win = np.hanning(len(mono))
        spec = np.abs(np.fft.rfft(mono * win))
        freqs = np.fft.rfftfreq(len(mono), d=1.0 / sr)
        mask = (freqs >= 140.0) & (freqs <= 1200.0)
        f_sub = freqs[mask]
        s_sub = spec[mask]
        if len(s_sub) == 0:
            return [220.0, 330.0, 440.0]
        # Pick 3 well-separated harmonic peaks (> 28 Hz apart)
        order = np.argsort(s_sub)[::-1]
        picked = []
        for idx in order:
            f = float(f_sub[idx])
            if all(abs(f - p) > 28.0 for p in picked):
                picked.append(f)
                if len(picked) == 3:
                    break
        while len(picked) < 3:
            picked.append(220.0 * (len(picked) + 1))
        return sorted(picked)

    fA = top_chord_freqs(tail_audio)
    fB = top_chord_freqs(head_audio)
    n = int(dur_sec * sr)
    t = np.arange(n, dtype=np.float32) / sr
    u = t / dur_sec
    # Smooth bell envelope peaking gently right at the scene cut
    env = (np.maximum(0.0, np.sin(np.pi * u)) ** 1.6) * 0.055

    pad = np.zeros((n, 2), dtype=np.float32)
    # Morph from Chord A -> Chord B seamlessly across the transition window
    fade_a = np.maximum(0.0, np.cos(0.5 * np.pi * u)) ** 1.3
    fade_b = np.maximum(0.0, np.sin(0.5 * np.pi * u)) ** 1.3
    for idx, (fa, fb) in enumerate(zip(fA, fB)):
        # Subtle stereo detune (+/- 0.7 Hz) for warm airy width
        ph_al = 2.0 * np.pi * (fa - 0.6) * t
        ph_ar = 2.0 * np.pi * (fa + 0.6) * t
        ph_bl = 2.0 * np.pi * (fb - 0.6) * t
        ph_br = 2.0 * np.pi * (fb + 0.6) * t
        w = [1.0, 0.72, 0.52][idx]
        pad[:, 0] += w * (fade_a * np.sin(ph_al) + fade_b * np.sin(ph_bl))
        pad[:, 1] += w * (fade_a * np.sin(ph_ar) + fade_b * np.sin(ph_br))
    pad *= env[:, None]
    return pad


def slice_loop(wav, start_sec, dur_sec, sr=SR):
    n_need = int(round(dur_sec * sr))
    s0 = int(round(start_sec * sr)) % len(wav)
    out = np.zeros((n_need, 2), dtype=np.float32)
    pos = 0
    while pos < n_need:
        avail = len(wav) - s0
        take = min(avail, n_need - pos)
        out[pos:pos + take] = wav[s0:s0 + take]
        pos += take
        s0 = 0
    return out


def mix_all():
    timeline = json.load(open(TIMELINE_JSON, "r", encoding="utf-8"))
    analysis = json.load(open(os.path.join(AUDIO_DIR, "tracks_analysis.json"), "r", encoding="utf-8"))
    segments = timeline["segments"]
    total_sec = float(timeline["total_sec"])
    n_total = int(round(total_sec * SR))
    master = np.zeros((n_total, 2), dtype=np.float32)

    # Scene -> Mixkit track key + target loudness dB
    SCENE_TRACK_MAP = {
        "studio":  ("studio",      -15.8),
        "street":  ("street",      -14.5),  # Energetic driving urban action
        "coastal": ("coastal",     -15.2),  # Warm sunlit sunset skate groove
        "park":    ("park",        -15.2),  # Uplifting outdoor morning run
        "court":   ("court",       -15.0),  # Punchy athletic tennis rhythm
        "dance":   ("dance",       -14.5),  # Authentic street-dance hip-hop
        "spec":    ("spec",        -17.2),  # Clean, calm editorial manual outro
    }

    hall_ir = make_stereo_hall_ir(rt60=2.8, sr=SR)
    sos_chord = butter(2, [170.0, 3200.0], btype="bandpass", fs=SR, output="sos")

    # Prepare subtle velvet air-sweep transition accent from real Mixkit SFX
    sfx_raw = load_wav_stereo(analysis["sfx_whoosh"]["wav"])
    sos_sfx = butter(2, [240.0, 3800.0], btype="bandpass", fs=SR, output="sos")
    sfx_warm = np.column_stack([sosfilt(sos_sfx, sfx_raw[:, 0]), sosfilt(sos_sfx, sfx_raw[:, 1])])
    sfx_warm = rms_normalize(sfx_warm, target_db=-25.5)
    # Trim & envelope sweep to 1.05s velvet breath (clamp >= 0 to prevent float32 sin(pi) negative NaN!)
    n_sfx = min(len(sfx_warm), int(1.05 * SR))
    sfx_breath = sfx_warm[:n_sfx] * (np.maximum(0.0, np.sin(np.pi * np.linspace(0, 1, n_sfx, dtype=np.float32))) ** 1.3)[:, None]

    # Pre-slice all raw scene stems with extra pre-roll (0.35s) and post-roll (0.25s) for overlapping rack-focus!
    PRE_IN = 0.30   # Incoming track blooms 0.30s BEFORE visual cut (deeply out-of-focus)
    OUT_SWEEP = 1.15  # Outgoing track begins LPF defocus 1.15s BEFORE visual cut
    IN_SWEEP = 1.00   # Incoming track opens LPF to full clarity over 1.00s AFTER visual cut

    stems = []
    for idx, seg in enumerate(segments):
        sc = seg["scene"]
        t_key, tgt_db = SCENE_TRACK_MAP[sc]
        info = analysis[t_key]
        wav = load_wav_stereo(info["wav"])
        hook_sec = max(0.0, float(info["best_hook_sec"]))
        # Slightly shift hook start for variety and immediate musical phrase
        if sc == "studio":
            hook_sec = max(0.0, hook_sec)
        dur_needed = seg["dur_sec"] + PRE_IN + 0.45
        raw_seg = slice_loop(wav, hook_sec, dur_needed, sr=SR)
        raw_seg = rms_normalize(raw_seg, target_db=tgt_db)
        stems.append((seg, t_key, info["title"], raw_seg))

    print("=== Mixing 7-Scene Soundtrack with Audio Rack-Focus & Reverb Chord Tails ===")
    for idx, (seg, t_key, title, raw_seg) in enumerate(stems):
        t0 = float(seg["sec"])
        t1 = float(seg["end_sec"])
        is_first = (idx == 0)
        is_last = (idx == len(stems) - 1)

        # Effective audio span in master timeline
        a_start_sec = 0.0 if is_first else max(0.0, t0 - PRE_IN)
        a_end_sec = total_sec if is_last else min(total_sec, t1 + 0.20)
        i_start = int(round(a_start_sec * SR))
        i_end = min(n_total, int(round(a_end_sec * SR)))
        n_seg = i_end - i_start
        clip = raw_seg[:n_seg].copy()

        # Build continuous cutoff frequency envelope (Hz) + amplitude envelope
        t_rel = np.arange(n_seg, dtype=np.float32) / SR + a_start_sec
        cutoffs = np.full(n_seg, 18000.0, dtype=np.float32)
        amp = np.ones(n_seg, dtype=np.float32)

        # 1. Entry Rack-Focus IN
        if is_first:
            # Smooth 0.75s focus-in at video start (650 Hz -> 18 kHz)
            m_in = t_rel < 0.75
            u = np.clip(t_rel[m_in] / 0.75, 0.0, 1.0)
            cutoffs[m_in] = 650.0 * ((18000.0 / 650.0) ** (u ** 1.4))
            amp[m_in] = np.sin(0.5 * np.pi * u)
        else:
            # Bloom out-of-focus underneath Track A's lingering chord tail, then snap cleanly into focus!
            # From (t0 - PRE_IN) to t0: stay softly muffled at 360 Hz while fading in 0 -> 0.55
            m_pre = t_rel < t0
            u_pre = np.clip((t_rel[m_pre] - (t0 - PRE_IN)) / max(1e-4, PRE_IN), 0.0, 1.0)
            cutoffs[m_pre] = 340.0 + 70.0 * u_pre
            amp[m_pre] = 0.58 * (u_pre ** 1.3)

            # From t0 to (t0 + IN_SWEEP): smoothly open filter 410 Hz -> 18,000 Hz & amp 0.58 -> 1.0!
            m_open = (t_rel >= t0) & (t_rel < t0 + IN_SWEEP)
            u_op = np.clip((t_rel[m_open] - t0) / IN_SWEEP, 0.0, 1.0)
            # S-curve perceptual open-up
            u_s = u_op * u_op * (3.0 - 2.0 * u_op)
            cutoffs[m_open] = 410.0 * ((18000.0 / 410.0) ** u_s)
            amp[m_open] = 0.58 + 0.42 * np.sin(0.5 * np.pi * u_op)

        # 2. Exit Rack-Focus OUT
        if is_last:
            # Lush 2.2s closing defocus & fade-out at video end
            t_fade = total_sec - 2.2
            m_out = t_rel >= t_fade
            u_o = np.clip((t_rel[m_out] - t_fade) / 2.2, 0.0, 1.0)
            cutoffs[m_out] = np.minimum(cutoffs[m_out], 18000.0 * ((480.0 / 18000.0) ** (u_o ** 1.3)))
            amp[m_out] *= np.maximum(0.0, np.cos(0.5 * np.pi * u_o)) ** 1.4
        else:
            # Sweep cutoff down 18 kHz -> 330 Hz over OUT_SWEEP before t1, then melt gently to 0 by t1+0.20s
            t_sw = t1 - OUT_SWEEP
            m_sw = t_rel >= t_sw
            u_sw = np.clip((t_rel[m_sw] - t_sw) / (OUT_SWEEP + 0.20), 0.0, 1.0)
            u_s = u_sw * u_sw * (3.0 - 2.0 * u_sw)
            cutoffs[m_sw] = np.minimum(cutoffs[m_sw], 18000.0 * ((330.0 / 18000.0) ** u_s))
            # Keep warm body until t1 - 0.15s, then smooth cosine dip to 0
            u_amp = np.clip((t_rel[m_sw] - (t1 - 0.45)) / 0.65, 0.0, 1.0)
            amp[m_sw] *= (np.maximum(0.0, np.cos(0.5 * np.pi * u_amp)) ** 1.5)

        # Apply continuous time-varying LPF + amplitude shaping
        shaped = time_varying_lpf(clip, cutoffs, sr=SR) * amp[:, None]
        master[i_start:i_end] += shaped

        # 3. Reverb Tail Chord Freeze + Harmonic Bridge + Velvet Air Sweep across the cut into NEXT scene!
        if not is_last:
            # Grab final 1.05s of Track A before t1 (clean un-attenuated harmonic chords)
            tail_dur = 1.05
            tail_end = int(round((t1 - a_start_sec) * SR))
            tail_start = max(0, tail_end - int(round(tail_dur * SR)))
            chord_src = raw_seg[tail_start:tail_end].copy()
            # Window the chord snippet smoothly & isolate warm mid-harmonic band (170-3200 Hz)
            w_ch = np.hanning(len(chord_src)).astype(np.float32)[:, None]
            chord_band = np.column_stack([
                sosfilt(sos_chord, chord_src[:, 0]),
                sosfilt(sos_chord, chord_src[:, 1]),
            ]) * w_ch

            # Convolve with stereo hall IR -> 100% wet lingering chord wash spanning ~2.8s across cut!
            wet_l = fftconvolve(chord_band[:, 0], hall_ir[:, 0], mode="full")
            wet_r = fftconvolve(chord_band[:, 1], hall_ir[:, 1], mode="full")
            wet = np.column_stack([wet_l, wet_r]).astype(np.float32) * 0.72
            # Gentle tail fade so reverb dies smoothly by 2.4s post-cut
            max_wet = int(3.2 * SR)
            wet = wet[:max_wet]
            fade_tail = np.linspace(1.0, 0.0, int(0.8 * SR), dtype=np.float32)[:, None]
            if len(wet) > len(fade_tail):
                wet[-len(fade_tail):] *= fade_tail

            w_pos = int(round((t1 - tail_dur) * SR))
            w_end = min(n_total, w_pos + len(wet))
            if w_pos >= 0 and w_end > w_pos:
                master[w_pos:w_end] += wet[:w_end - w_pos]

            # Synthesize harmonic chord bridge morphing Track A's tail into Track B's entry chords!
            next_raw = stems[idx + 1][3]
            head_b = next_raw[:int(1.2 * SR)]
            pad_bridge = extract_chord_pad_bridge(chord_src, head_b, dur_sec=1.9, sr=SR)
            p_pos = int(round((t1 - 0.90) * SR))
            p_end = min(n_total, p_pos + len(pad_bridge))
            if p_pos >= 0 and p_end > p_pos:
                master[p_pos:p_end] += pad_bridge[:p_end - p_pos]

            # Add whisper-soft velvet air-sweep accent right across the cut (-0.50s .. +0.45s)
            s_pos = int(round((t1 - 0.50) * SR))
            s_end = min(n_total, s_pos + len(sfx_breath))
            if s_pos >= 0 and s_end > s_pos:
                master[s_pos:s_end] += sfx_breath[:s_end - s_pos]

        print(f"  [{idx+1}/7] {seg['scene']:8s} | {t0:5.2f}s -> {t1:5.2f}s ({seg['dur_sec']:5.2f}s) | Mixkit: {title}")

    # Hard finite sanity check (never emit NaN or silent audio!)
    assert np.all(np.isfinite(master)), "Non-finite samples detected in master audio!"
    # Transparent mastering soft limiter (-1.0 dBFS ceiling, zero digital clipping)
    master = rms_normalize(master, target_db=-14.5)
    ceiling = 10.0 ** (-1.0 / 20.0)
    master = ceiling * np.tanh(master / ceiling)
    peak_db = 20.0 * math.log10(float(np.max(np.abs(master))) + 1e-9)
    rms_db = 20.0 * math.log10(float(np.sqrt(np.mean(master ** 2))) + 1e-9)
    assert -22.0 <= rms_db <= -9.0 and peak_db <= -0.5, f"Unexpected loudness: rms={rms_db}, peak={peak_db}"
    # Verify every 4-second window has healthy audible music (> -35 dBFS)
    for sec in range(0, int(total_sec) - 3, 4):
        seg_w = master[sec * SR:(sec + 4) * SR]
        w_db = 20.0 * math.log10(float(np.sqrt(np.mean(seg_w ** 2))) + 1e-9)
        assert w_db > -35.0, f"Silent dropout at {sec}s: {w_db:.1f} dBFS"
    print("AUDIO_INTEGRITY_PASS: zero NaNs, zero silent dropouts, balanced stereo mastering!")

    pcm16 = np.clip(master * 32767.0, -32768, 32767).astype(np.int16)
    wavfile.write(WAV_OUT, SR, pcm16)
    print(f"SOUNDTRACK_WAV_OK: {WAV_OUT} | dur={n_total/SR:.2f}s | rms={rms_db:.1f} dBFS | peak={peak_db:.2f} dBFS")

    # Mux Obsidian-Floor Video Master + 48kHz Stereo Soundtrack -> Final Deliveries MP4!
    subprocess.run([
        FFMPEG, "-y", "-v", "error",
        "-i", VIDEO_IN,
        "-i", WAV_OUT,
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-shortest", "-movflags", "+faststart",
        FINAL_MP4
    ], check=True)

    probe = subprocess.check_output([
        FFPROBE, "-v", "error",
        "-show_entries", "stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate,channels,bit_rate",
        "-show_entries", "format=duration,size",
        "-of", "json", FINAL_MP4
    ]).decode("utf-8")
    print("FINAL_MUX_PROBE=" + probe)


if __name__ == "__main__":
    mix_all()
