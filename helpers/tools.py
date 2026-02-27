import math
import wave
import struct

def get_sine_value(freq: float = 440, t: float = 0, phi: float = 0) -> float:
    """
    Calculates the value of a sine wave at a specific point in time.
    
    :param freq: Frequency in Hertz (Hz)
    :param t: Time instant in seconds (s)
    :param phi: Phase shift in radians (rad)
    :return: The normalized sine value (-1.0 to 1.0) at time t
    """
    # Formula: y(t) = sin(2 * pi * f * t + phi)
    return math.sin(2 * math.pi * freq * t + phi)

def gen_wav_data_for_tone(tone_freq=440, tone_phi=0, tone_amplitude=1.0, wav_nchannels=2, wav_sampwidth=2, wav_framerate=44100, wav_nframes=10, wav_duration_override=0) -> list[int]:
    """
    Generates raw PCM audio data for a sine tone.
    
    :param tone_freq: Frequency of the tone
    :param tone_phi: Initial phase shift
    :param tone_amplitude: Amplitude scale (range -1.0 to 1.0)
    :param wav_nchannels: Number of audio channels (e.g., 1 for mono, 2 for stereo)
    :param wav_sampwidth: Sample width in bytes (1, 2, or 4)
    :param wav_framerate: Sampling rate (samples per second)
    :param wav_nframes: Number of frames to generate
    :param wav_duration_override: If > 0, duration in seconds to calculate nframes
    :return: List of integers representing PCM samples
    """
    data = []

    # Clamp amplitude to [-1, 1] range
    amplitude = max(-1.0, min(1.0, tone_amplitude))

    # Determine the total number of frames to generate
    if wav_duration_override != 0:
        total_frames = int(wav_duration_override * wav_framerate)
    else:
        total_frames = wav_nframes

    # Calculate the maximum amplitude based on sample width (bytes)
    is_eight_bit = (wav_sampwidth == 1)
    max_amplitude = (2**(8 * wav_sampwidth - 1)) - 1
    
    for i in range(total_frames):
        # Calculate time based on current frame index and sample rate
        current_time = i / wav_framerate
        
        # Get normalized sine value (-1.0 to 1.0)
        raw_sample = get_sine_value(freq=tone_freq, t=current_time, phi=tone_phi)

        # Apply the amplitude factor
        scaled_sample = raw_sample * amplitude

        # Scale the sample according to bit depth
        if is_eight_bit:
            # 8-bit audio is typically unsigned PCM (0-255)
            # Center is 128. Scaling: (sample * 127) + 128
            sample = int((scaled_sample + 1.0) * 127.5)
        else:
            # 16-bit and 32-bit are typically signed PCM
            sample = int(scaled_sample * max_amplitude)

        # Append the sample for each channel (interleaved)
        for _ in range(wav_nchannels):
            data.append(sample)

    return data

def save_wav_file(data: list[int], nchannels: int, sampwidth: int, framerate: int, filename: str | None = None) -> str:
    """
    Saves a list of PCM samples into a .wav file using the standard wave library.
    If no filename is provided, it asks for one via console.
    
    :param data: List of integer samples
    :param nchannels: Number of channels
    :param sampwidth: Bytes per sample (1, 2, or 4)
    :param framerate: Sampling rate in Hz
    :param filename: Optional path to the output file
    """
    # If filename is not provided, prompt user in console
    if filename is None:
        filename = input("Enter the filename for the WAV output (default=output.wav): ").strip()
        if filename == "":
            filename = "output.wav"
        # Add extension if missing
        if not filename.lower().endswith('.wav'):
            filename += '.wav'

    with wave.open(filename, 'w') as wav_file:
        wav_file.setnchannels(nchannels)
        wav_file.setsampwidth(sampwidth)
        wav_file.setframerate(framerate)
        
        # Determine the pack format based on sample width
        if sampwidth == 1:
            fmt = f"{len(data)}B"  # Unsigned 8-bit
        elif sampwidth == 2:
            fmt = f"{len(data)}h"  # Signed 16-bit
        elif sampwidth == 4:
            fmt = f"{len(data)}i"  # Signed 32-bit
        else:
            raise ValueError("Unsupported sample width")

        # Pack the integer list into bytes and write
        frames = struct.pack(fmt, *data)
        wav_file.writeframes(frames)
    
    return filename

if __name__ == '__main__':
    # Configuration for tone generation
    TARGET_FREQ = 105       # A4 note
    TARGET_AMPLITUDE = 0.5  # 50% volume (range -1.0 to 1.0)
    CHANNELS = 2            # Stereo
    SAMP_WIDTH = 2          # 16-bit (2 bytes)
    FRAME_RATE = 44100      # CD Quality
    DURATION = 2 #((float)1/FRAME_RATE)*100000
    
    # Generate data
    pcm_data = gen_wav_data_for_tone(
        tone_freq=TARGET_FREQ,
        tone_phi=math.pi/2,
        tone_amplitude=TARGET_AMPLITUDE,
        wav_nchannels=CHANNELS,
        wav_sampwidth=SAMP_WIDTH,
        wav_framerate=FRAME_RATE,
        wav_duration_override=DURATION
    )

    # Output results to console
    print(f"Generated {len(pcm_data)} total samples ({len(pcm_data)//CHANNELS} frames).")
    print(f"Sample width: {SAMP_WIDTH} bytes ({SAMP_WIDTH*8} bits)")
    print(f"Tone Amplitude: {TARGET_AMPLITUDE}")
    
    # Print 10 samples for each channel
    print("\nFirst 10 samples per channel:")
    for ch in range(CHANNELS):
        # Slice the data for the current channel
        channel_samples = [pcm_data[i] for i in range(ch, min(len(pcm_data),CHANNELS*10), CHANNELS)]
        print(f"  Channel {ch}: {channel_samples}")
    
    print(f"\nMax value found: {max(pcm_data)}")

    # Save to file
    try:
        final_name = save_wav_file(pcm_data, CHANNELS, SAMP_WIDTH, FRAME_RATE)
        print(f"\nSuccessfully saved tone to: {final_name}")
    except Exception as e:
        print(f"\nError saving file: {e}")