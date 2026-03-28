import socket
import time
import subprocess
import struct

VIDEO_PATH = "drone_test.mp4"
UDP_IP = "127.0.0.1"
UDP_PORT = 5500

CHUNK_SIZE = 1400  

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

process = subprocess.Popen(
    [
        "./ffmpeg.exe",
        "-re",                 
        "-i", VIDEO_PATH,
        "-an",
        "-c:v", "copy",
        "-f", "h264",
        "pipe:1"
    ],
    stdout=subprocess.PIPE,
    stderr=subprocess.DEVNULL,
    bufsize=0
)

print("[Dock] Streaming...")

while True:
    chunk = process.stdout.read(CHUNK_SIZE)
    if not chunk:
        break

    send_time = time.perf_counter()

    header = struct.pack("d", send_time)

    sock.sendto(header + chunk, (UDP_IP, UDP_PORT))