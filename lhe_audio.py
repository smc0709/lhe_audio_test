# Audio Converter (MP3/WAV to LHE and vice versa)
# This version uses low-level file manipulation (wave, struct) 
# and requires the non-standard 'mp3' decoder library.


#####   IMPORTS   #####

import mp3 # Non-standard MP3 decoding library (must be installed separately)
import wave # Standard library for reading/writing WAV files
import winsound # Windows-specific sound playback module
import struct # Standard library for packing/unpacking C-type data (used for PCM samples)
import os
import json
import base64 # Used to encode raw PCM bytes for JSON storage
import statistics # Standard library for statistical functions

from helpers.myprints import *


#####   CONSTANTS   #####

# Constant for sample width (16-bit or 2 bytes per sample, typical CD quality)
SAMPLE_WIDTH = 2 

# Boolean to control whether detailed statistical data reports are printed during LHE processing.
SHOW_DATA_STATS = True


#####   CLASS   #####
class DataStats:
	"""
	A class to hold and calculate various statistical metrics for audio samples.
	The results are stored in the 'stats' dictionary.
	"""
	def __init__(self, samples, name="Unnamed Dataset"):
		self.stats = {}
		self.name = name # New property for dataset identification

		if samples and len(samples) > 0:
			self.stats['num_samples'] = len(samples)
			self.stats['sample_max'] = max(samples)
			self.stats['sample_min'] = min(samples)
			self.stats['sample_avg'] = statistics.mean(samples)
			self.stats['sample_median'] = statistics.median(samples)
			
			# --- Additional Metrics from 'statistics' ---
			try:
				# Geometric mean requires non-negative data. Audio samples are signed (can be negative).
				# We handle the potential ValueError gracefully.
				positive_samples = [abs(s) for s in samples if abs(s) > 0]
				if positive_samples:
					self.stats['geometric_mean'] = statistics.geometric_mean(positive_samples)
				else:
					self.stats['geometric_mean'] = 0.0
			except ValueError:
				self.stats['geometric_mean'] = 0.0
			
			# Mode / Multimode
			# multimode is used as it handles cases where there are multiple modes
			try:
				self.stats['mode'] = statistics.multimode(samples) 
			except Exception:
				self.stats['mode'] = [] # Fallback for unexpected errors
			
			# Standard Deviation and Variance require at least two data points
			if len(samples) > 1:
				self.stats['stdev'] = statistics.stdev(samples)
				self.stats['variance'] = statistics.variance(samples)
			else:
				self.stats['stdev'] = 0.0
				self.stats['variance'] = 0.0
		else:
			# Default values for empty data set
			self.stats = {
				'num_samples': 0,
				'sample_max': 0,
				'sample_min': 0,
				'sample_avg': 0.0,
				'sample_median': 0.0,
				'geometric_mean': 0.0,
				'mode': [],
				'stdev': 0.0,
				'variance': 0.0
			}

	def __str__(self):
		"""
		Provides a formatted string representation of the statistics for printing.
		"""
		# Format mode list nicely (showing only the first 5 modes if many exist)
		mode_str = ', '.join(map(str, self.stats['mode'][:5]))
		if len(self.stats['mode']) > 5:
			mode_str += '...'

		return (
			f"{f"+--- {self.name} Stats ---".ljust(69,"-")}+\n"
			f"{f"| Samples: {self.stats['num_samples']} | Max: {self.stats['sample_max']} | Min: {self.stats['sample_min']}".ljust(69," ")}|\n"
			f"{f"| Avg: {self.stats['sample_avg']:.2f} | Median: {self.stats['sample_median']:.2f}".ljust(69," ")}|\n"
			f"{f"| Geometric Mean (Abs): {self.stats['geometric_mean']:.2f}".ljust(69," ")}|\n"
			f"{f"| StDev: {self.stats['stdev']:.2f} | Variance: {self.stats['variance']:.2f}".ljust(69," ")}|\n"
			f"{f"| Mode (Top 5): [{mode_str}]".ljust(69," ")}|\n"
			f"{f"+----{"-"*len(self.name)}----------".ljust(69,"-")}+\n"
		)
		# f"+--- {self.name} Stats ---\n"
		# f"| Samples: {self.stats['num_samples']} | Max: {self.stats['sample_max']} | Min: {self.stats['sample_min']}\n"
		# f"| Avg: {self.stats['sample_avg']:.2f} | Median: {self.stats['sample_median']:.2f}\n"
		# f"| Geometric Mean (Abs): {self.stats['geometric_mean']:.2f}\n"
		# f"| StDev: {self.stats['stdev']:.2f} | Variance: {self.stats['variance']:.2f}\n"
		# f"| Mode (Top 5): [{mode_str}]\n"
		# f"+----{"-"*len(self.name)}----------\n"




#####   HELPER FUNCTIONS   #####

def lhe_encode(wav_sample):
	"""LHE Encoding function: Converts a WAV sample value to an LHE value."""
	# Current LHE scheme: Subtract 1 from the WAV sample value
	return wav_sample - 1

def lhe_decode(lhe_sample):
	"""LHE Decoding function: Converts an LHE sample value back to a WAV value."""
	# Current LHE scheme: Add 1 to the LHE sample value
	return lhe_sample + 1


def process_pcm_samples(raw_data, sample_width, channels, operation):
	"""
	Reads raw PCM data bytes, applies an operation (encode/decode) to each sample,
	and returns the modified raw PCM data bytes and the list of original samples.
	Assumes little-endian 16-bit (short) samples.
	
	Args:
		raw_data (bytes): The raw PCM data to process.
		sample_width (int): The number of bytes per sample (must be 2).
		channels (int): The number of channels.
		operation (function): The function to apply to each sample (lhe_encode or lhe_decode).
	
	Returns:
		tuple: (modified_raw_data: bytes, original_samples: tuple of int)
	"""
	if sample_width != 2:
		print("ERROR: LHE processing is currently only supported for 16-bit (2-byte) samples.")
		return b'', []
	
	# Format string for unpacking 16-bit signed shorts (<h for little-endian short)
	# Total samples = length of data / sample width
	num_samples = len(raw_data) // sample_width
	format_string = f'<{num_samples}h'
	
	# 1. Unpack all samples into a tuple of integers
	try:
		samples = struct.unpack(format_string, raw_data)
	except struct.error as e:
		print(f"ERROR: Could not unpack PCM data. Data length: {len(raw_data)}. Error: {e}")
		return b'', []

	# 2. Apply the operation (encode or decode) to each sample
	modified_samples = [operation(sample) for sample in samples]
	
	# Note: We return 'samples' (data BEFORE operation) for stats calculation in the caller functions.
	
	# 3. Pack the modified samples back into a raw byte string
	modified_raw_data = struct.pack(format_string, *modified_samples)
	
	return modified_raw_data, samples


#####   FUNCTIONS   #####

def gen_wav_from_mp3(input_filename='file_example_MP3_700KB.mp3', output_filename='output.wav'):
	"""
	1. Converts an MP3 file to WAV format using the low-level 'mp3' and 'wave' modules.
	"""
	if not os.path.exists(input_filename):
		print(f"ERROR: Input file '{input_filename}' not found.")
		print("Please ensure an MP3 file with this name is in the current directory.")
		return

	print(f"Starting MP3 to WAV conversion: '{input_filename}' -> '{output_filename}'...")

	try:
		with open(input_filename, 'rb') as read_file:
			# Decode mp3 file
			decoder = mp3.Decoder(read_file)

			# Get metadata from decoder
			sample_rate = decoder.get_sample_rate()
			num_channels = decoder.get_channels()
			print(f"Decoder Metadata: Sample Rate: {sample_rate}, Channels: {num_channels}")
			
			# Open WAV file for writing
			with wave.open(output_filename, 'wb') as wav_file:
				# Set WAV metadata
				wav_file.setnchannels(num_channels)
				wav_file.setsampwidth(SAMPLE_WIDTH) # Assuming 16-bit output from mp3 decoder
				wav_file.setframerate(sample_rate)

				# Read and write PCM data chunks until end of stream
				while True:
					try:
						# Read 4000 bytes of PCM data (buffer size)
						pcm_data = decoder.read(4000)
					except:
						# Catch exceptions (often signals EOF in some mp3 implementations)
						pcm_data = None
						break
					
					if pcm_data:
						wav_file.writeframes(pcm_data)
					else:
						# EOF reached cleanly
						break
				
			print(f"MP3 to WAV conversion complete. File saved to '{output_filename}'.")

	except Exception as e:
		print(f"An error occurred during MP3 to WAV conversion (check 'mp3' library installation): {e}")

	return

def wav_to_lhe(input_filename='output.wav', output_filename='lhe_audio.lhe'):
	"""
	2. Converts a WAV file to LHE encoding.
	
	LHE encoding consists of:
	- Reading all raw PCM samples from the WAV file.
	- Applying the lhe_encode function to each sample.
	- Saving metadata and modified raw data (base64 encoded) in JSON format.
	"""
	if not os.path.exists(input_filename):
		print(f"ERROR: Input WAV file '{input_filename}' not found.")
		return

	print(f"Starting WAV to LHE encoding (LHE Sample = WAV Sample - 1): '{input_filename}' -> '{output_filename}'...")
	
	try:
		with wave.open(input_filename, 'rb') as wav_file:
			# Get WAV file metadata
			print(wav_file.getparams())
			sample_rate = wav_file.getframerate()
			num_channels = wav_file.getnchannels()
			sample_width = wav_file.getsampwidth()
			num_frames = wav_file.getnframes()
			
			if sample_width != SAMPLE_WIDTH:
				print(f"ERROR: WAV file sample width ({sample_width}) is not supported. Only 16-bit ({SAMPLE_WIDTH}) is supported.")
				return

			# Read all raw PCM frames
			raw_frames = wav_file.readframes(num_frames)
			
			# 1. Apply LHE encoding using the named function
			lhe_raw_data, original_samples = process_pcm_samples(raw_frames, sample_width, num_channels, lhe_encode)
			
			if not lhe_raw_data:
				print("LHE encoding failed due to PCM processing error.")
				return
			
			# Get statistics on original samples
			if SHOW_DATA_STATS:
				stats = DataStats(samples=original_samples, name="Original WAV Data")
				print(stats)

			# 2. Encode raw LHE bytes to base64 for JSON compatibility
			lhe_base64_data = base64.b64encode(lhe_raw_data).decode('utf-8')
			
			# 3. Create the LHE data object
			lhe_data = {
				"metadata": {
					"sample_rate": sample_rate,
					"channels": num_channels,
					"sample_width": sample_width, 
					"lhe_scheme": "sample_minus_1_raw_pcm" # Document the encoding scheme
				},
				"lhe_raw_base64": lhe_base64_data # Raw LHE PCM data, base64 encoded
			}

			# 4. Save to a JSON file (.lhe)
			with open(output_filename, 'w') as f:
				json.dump(lhe_data, f)

			print(f"LHE Encoding complete. File saved to '{output_filename}'.")
			print(f"Original frames: {num_frames}, LHE raw data size: {len(lhe_raw_data)} bytes.")

	except Exception as e:
		print(f"An error occurred during WAV to LHE encoding: {e}")


def lhe_to_wav(input_filename='lhe_audio.lhe', output_filename='restored_output.wav'):
	"""
	3. Converts an LHE file (simulated) back to WAV.

	LHE to WAV decoding consists of:
	- Reading the LHE metadata and raw data.
	- Applying the lhe_decode function to each sample.
	- Writing the new WAV file.
	"""
	if not os.path.exists(input_filename):
		print(f"ERROR: Input LHE file '{input_filename}' not found.")
		return

	print(f"Starting LHE to WAV decoding (WAV Sample = LHE Sample + 1): '{input_filename}' -> '{output_filename}'...")

	try:
		# 1. Load the LHE file (JSON)
		with open(input_filename, 'r') as f:
			lhe_data = json.load(f)
		
		metadata = lhe_data["metadata"]
		
		# 2. Decode the raw LHE bytes from base64
		lhe_raw_data = base64.b64decode(lhe_data["lhe_raw_base64"])
		
		sample_rate = metadata["sample_rate"]
		num_channels = metadata["channels"]
		sample_width = metadata["sample_width"]
		
		# 3. Apply LHE Decoding using the named function
		restored_raw_data, lhe_samples = process_pcm_samples(lhe_raw_data, sample_width, num_channels, lhe_decode)
		
		if not restored_raw_data:
			print("LHE decoding failed due to PCM processing error.")
			return
		
		# Get statistics on restored samples (which are the samples AFTER the decode operation)
		if SHOW_DATA_STATS:
			# Note: The samples returned by process_pcm_samples here are the LHE values
			# that were *fed* into lhe_decode. We calculate stats on the *output* samples.
			# For stats on the output, we must re-unpack the restored_raw_data bytes.
			# To avoid re-unpacking, we pass the raw data bytes of the LHE file here,
			# but we need the restored samples for comparison.
			
			# Since lhe_decode is called inside process_pcm_samples, the *original_samples* # returned by process_pcm_samples (which is what we call lhe_samples here) 
			# are the LHE values (before the +1 operation). 
			
			# To show stats of the RESTORED WAV data, we must unpack the final data.
			num_samples = len(restored_raw_data) // sample_width
			format_string = f'<{num_samples}h'
			restored_samples = struct.unpack(format_string, restored_raw_data)

			stats = DataStats(samples=restored_samples, name="Restored WAV Data")
			print(stats)

		# 4. Save the new WAV file
		with wave.open(output_filename, 'wb') as wav_file:
			wav_file.setnchannels(num_channels)
			wav_file.setsampwidth(sample_width)
			wav_file.setframerate(sample_rate)
			wav_file.writeframes(restored_raw_data)

		print(f"LHE to WAV decoding complete. File saved to '{output_filename}'.")
		print(f"Restored sample rate: {sample_rate} Hz.")
		
	except Exception as e:
		print(f"An error occurred during LHE to WAV decoding: {e}")


#####   MAIN   #####

if __name__ == '__main__':
	#(
		#  _      _    _ ______                   _ _       
		# | |    | |  | |  ____|                 | (_)      
		# | |    | |__| | |__      __ _ _   _  __| |_  ___  
		# | |    |  __  |  __|    / _` | | | |/ _` | |/ _ \ 
		# | |____| |  | | |____  | (_| | |_| | (_| | | (_) |
		# |______|_|  |_|______|  \__,_|\__,_|\__,_|_|\___/ 
	#)
	print("\n"\
		"  _      _    _ ______                   _ _       \n"\
		" | |    | |  | |  ____|                 | (_)      \n"\
		" | |    | |__| | |__      __ _ _   _  __| |_  ___  \n"\
		" | |    |  __  |  __|    / _` | | | |/ _` | |/ _ \\ \n"\
		" | |____| |  | | |____  | (_| | |_| | (_| | | (_) |\n"\
		" |______|_|  |_|______|  \\__,_|\\__,_|\\__,_|_|\\___/ \n"\
		"\n"\
	)
	print("-" * 50)

	# ===============================================
	# 1. MP3 to WAV Conversion
	# ===============================================
	input_mp3 = 'file_example_MP3_700KB.mp3'
	output_wav = 'step1_output.wav'
	# # Ensure 'file_example_MP3_700KB.mp3' exists or change the name here.
	# gen_wav_from_mp3(input_filename=input_mp3, output_filename=output_wav)
	# print("-" * 50)


	try:
		with wave.open(output_wav, 'rb') as wav_file:
			raw_frames = wav_file.readframes(-1)
			# print(raw_frames[0:20000])
			print(wav_file.getparams())

			printhex(raw_frames[11000:15000])
			exit(0)
			# Get WAV file metadata
			print(wav_file.getparams())
			sample_rate = wav_file.getframerate()
			num_channels = wav_file.getnchannels()
			sample_width = wav_file.getsampwidth()
			num_frames = wav_file.getnframes()
			
			if sample_width != SAMPLE_WIDTH:
				print(f"ERROR: WAV file sample width ({sample_width}) is not supported. Only 16-bit ({SAMPLE_WIDTH}) is supported.")
				exit(0)

			# Read all raw PCM frames
			raw_frames = wav_file.readframes(num_frames)
			
			# 1. Apply LHE encoding using the named function
			lhe_raw_data, original_samples = process_pcm_samples(raw_frames, sample_width, num_channels, lhe_encode)
			
			if not lhe_raw_data:
				print("LHE encoding failed due to PCM processing error.")
				exit(0)
			
			# Get statistics on original samples
			if SHOW_DATA_STATS:
				stats = DataStats(samples=original_samples, name="Original WAV Data")
				print(stats)

			# 2. Encode raw LHE bytes to base64 for JSON compatibility
			lhe_base64_data = base64.b64encode(lhe_raw_data).decode('utf-8')
			
			# 3. Create the LHE data object
			lhe_data = {
				"metadata": {
					"sample_rate": sample_rate,
					"channels": num_channels,
					"sample_width": sample_width, 
					"lhe_scheme": "sample_minus_1_raw_pcm" # Document the encoding scheme
				},
				"lhe_raw_base64": lhe_base64_data # Raw LHE PCM data, base64 encoded
			}

			# 4. Save to a JSON file (.lhe)
			with open("aaaaaaaa", 'w') as f:
				json.dump(lhe_data, f)

			print(f"LHE Encoding complete. File saved to '{output_filename}'.")
			print(f"Original frames: {num_frames}, LHE raw data size: {len(lhe_raw_data)} bytes.")

	except Exception as e:
		print(f"An error occurred during WAV to LHE encoding: {e}")

	# ===============================================
	# 2. WAV to LHE Conversion (Encoding: Sample - 1)
	# ===============================================
	output_lhe = 'step2_translation.lhe'
	wav_to_lhe(input_filename=output_wav, output_filename=output_lhe)
	print("-" * 50)
	
	# ===============================================
	# 3. LHE to WAV Conversion (Decoding: Sample + 1)
	# ===============================================
	final_wav = 'step3_restored_translation.wav'
	lhe_to_wav(input_filename=output_lhe, output_filename=final_wav)
	print("-" * 50)
	print("FULL PROCESS COMPLETE: MP3 -> WAV -> LHE (Translation) -> WAV (Restored)")
	
	# Optional: Windows only playback (requires 'winsound' import)
	# try:
	# 	if os.path.exists(final_wav):
	# 		print(f"Attempting to play restored audio using winsound...")
	# 		winsound.PlaySound(final_wav, winsound.SND_FILENAME)
	# except Exception as e:
	# 	print(f"Playback failed (winsound is Windows-only or file issue): {e}")

	print("\n\n")
