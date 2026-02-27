def printbin(b_data):
	print(convert_to_bin(b_data))

def convert_to_bin(b_data):
    """
    Converts a bytes object to a formatted binary string.
    Spaced by 1 space per byte and 4 spaces after every 4 bytes.
    """
    binary_bytes = [format(b, '08b') for b in b_data]
    output = []
    
    for i, bin_val in enumerate(binary_bytes):
        output.append(bin_val)
        # Check if it's the end of a 4-byte block, but not the very last byte
        if (i + 1) % 4 == 0 and (i + 1) != len(binary_bytes):
            output.append("    ")  # 4 spaces
        # Otherwise, just add a single space if not the last byte
        elif (i + 1) != len(binary_bytes):
            output.append(" ")
            
    return "".join(output)

# # Example Usage:
# example_input = b"Hello World!"
# print(printbin(example_input))
# 01001000 01100101 01101100 01101100    01101111 00100000 01010111 01101111    01110010 01101100 01100100 00100001


def printhex(b_data):
	print(convert_to_hex(b_data))

def convert_to_hex(b_data):
    """
    Converts a bytes object to formatted hex.
    1 space between bytes, 4 spaces after every 4 bytes.
    """
    # Convert each byte to a 2-character hex string
    hex_bytes = [f"{b:02x}" for b in b_data]
    output = []
    
    for i, hex_val in enumerate(hex_bytes):
        output.append(hex_val)
        
        # Add 4 spaces after every 4th byte, unless it's the last one
        if (i + 1) % 4 == 0 and (i + 1) != len(hex_bytes):
            output.append("    ")
        # Add 1 space between all other bytes, unless it's the last one
        elif (i + 1) != len(hex_bytes):
            output.append(" ")
            
    return "".join(output)

# # Example Usage:
# example_input = b"Hello World!"
# print(printhex(example_input))
# # Output: 48 65 6c 6c    6f 20 57 6f    72 6c 64 21


def test_myprints():
	example_input = b"Hello World!"
	print()
	print("B-String:")
	print(example_input)
	print()
	print("Hexadecimal:")
	printhex(example_input)
	print()
	print("Binary:")
	printbin(example_input)


if __name__ == '__main__':
	test_myprints()
