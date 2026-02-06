import os
import subprocess

files = os.listdir("Vedios")
print(files)

for file in files:
    # print(file)
    tutorial_no = file.split("- Brain Stack")[0].split(" #")[1]
    file_name = file.split("--")[0]
    print(tutorial_no,file_name)
    subprocess.run(["ffmpeg","-i",f"Vedios/{file}",f"audios/{tutorial_no}_{file_name}.mp3"])