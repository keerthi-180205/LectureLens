import os
import subprocess

files = os.listdir("videos")
print(files)

for file in files:
    try:
        tutorial_no = file.split("- Brain Stack")[0].split(" #")[1].strip()
        file_name = file.split("--")[0]
        output_path = f"audios/{tutorial_no} _{file_name}.mp3"
        if os.path.exists(output_path):
            print(f"Skipping {file_name}, already converted")
            continue
        print(tutorial_no, file_name)
        subprocess.run(["ffmpeg", "-i", f"videos/{file}", output_path])
    except Exception as e:
        print(f"Error processing {file}: {e}")