"""Turn a 9:16 story card into a short Reel: slow push-in on the card, silent audio track, H.264 1080x1920 30 fps.

Only our own cards are used (photo from a free licence + our headline), so there is no reused video.
Instagram's licensed music can't be added through the API; add a sound in the app if you want one.
"""
import os, subprocess


def ffmpeg():
    return os.environ.get('AUTOCLIP_FFMPEG_PATH') or os.environ.get('FFMPEG') or 'ffmpeg'


def make_reel(card_jpg, out_mp4, seconds=8, fps=30):
    frames = seconds * fps
    vf = (f"[0:v]scale=2160:3840,zoompan=z='1+0.04*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
          f":d={frames}:s=1080x1920:fps={fps},format=yuv420p[v]")
    cmd = [ffmpeg(), '-y', '-loglevel', 'error', '-loop', '1', '-i', card_jpg,
           '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo',
           '-filter_complex', vf, '-map', '[v]', '-map', '1:a', '-t', str(seconds),
           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '22', '-profile:v', 'high',
           '-c:a', 'aac', '-b:a', '64k', '-shortest', '-movflags', '+faststart', out_mp4]
    subprocess.run(cmd, check=True)
    return out_mp4
