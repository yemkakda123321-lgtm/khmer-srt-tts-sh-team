import streamlit as st
import asyncio
import edge_tts
import os
import re
from moviepy.editor import AudioFileClip, CompositeAudioClip
from datetime import datetime
from threading import Thread

# មុខងារសម្រាប់រត់ Async ក្នុង Thread (ដោះស្រាយ Runtime Error)
def run_async_in_thread(coro):
    new_loop = asyncio.new_event_loop()
    def start_loop(loop):
        asyncio.set_event_loop(loop)
        loop.run_forever()
    t = Thread(target=start_loop, args=(new_loop,))
    t.start()
    future = asyncio.run_coroutine_threadsafe(coro, new_loop)
    try:
        return future.result()
    finally:
        new_loop.call_soon_threadsafe(new_loop.stop)
        t.join()

def srt_time_to_seconds(time_str):
    try:
        time_obj = datetime.strptime(time_str.strip().replace(',', '.'), '%H:%M:%S.%f')
        return time_obj.hour * 3600 + time_obj.minute * 60 + time_obj.second + time_obj.microsecond / 1000000
    except: return 0

def parse_srt(srt_text):
    pattern = r'(\d+)\n(\d{2}:\d{2}:\d{2},\d{3}) --> (\d{2}:\d{2}:\d{2},\d{3})\n(.*?)(?=\n\n|\Z)'
    matches = re.findall(pattern, srt_text, re.DOTALL)
    return [{"start": srt_time_to_seconds(m[1]), "text": m[3].replace('\n', ' ').strip()} for m in matches]

async def get_audio_data(text, voice):
    if not text.strip(): return None
    try:
        communicate = edge_tts.Communicate(text, voice, rate="+10%")
        audio_data = b""
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_data += chunk["data"]
        return audio_data if audio_data else None
    except: return None

async def process_all(srt_data, voice):
    tasks = [get_audio_data(item["text"], voice) for item in srt_data]
    # return_exceptions=True ជួយឱ្យកម្មវិធីមិនគាំងទោះមានឃ្លាខ្លះ Error
    return await asyncio.gather(*tasks, return_exceptions=True)

# --- UI Layout ---
st.set_page_config(page_title="SH DRAMA STUDIO PRO", layout="wide")
st.title("🎭 Khmer AI Voice Sync (Full Version)")

srt_input = st.text_area("បញ្ចូល SRT របស់អ្នក", height=300)
selected_voice = st.selectbox("ជ្រើសរើសសំឡេង", ["km-KH-PisethNeural", "km-KH-SreymomNeural"])

if st.button("🚀 ចាប់ផ្តើមបំប្លែង"):
    if srt_input.strip():
        srt_data = parse_srt(srt_input)
        if srt_data:
            with st.spinner("កំពុងដំណើរការ..."):
                results = run_async_in_thread(process_all(srt_data, selected_voice))
                
                clips = []
                temp_files = []
                
                for i, (item, audio_bytes) in enumerate(zip(srt_data, results)):
                    if isinstance(audio_bytes, bytes) and audio_bytes:
                        fname = f"temp_{i}.mp3"
                        with open(fname, "wb") as f: f.write(audio_bytes)
                        temp_files.append(fname)
                        clip = AudioFileClip(fname).set_start(item["start"])
                        clips.append(clip)
                
                if clips:
                    final_audio = CompositeAudioClip(clips)
                    output_name = "final_output.mp3"
                    final_audio.write_audiofile(output_name, fps=44100, logger=None)
                    
                    with open(output_name, "rb") as f:
                        st.audio(f.read())
                        st.download_button("ទាញយក MP3", f, file_name="sh_drama_final.mp3")
                    
                    # លុបឯកសារបណ្ដោះអាសន្ន
                    final_audio.close()
                    for c in clips: c.close()
                    for f in temp_files: 
                        if os.path.exists(f): os.remove(f)
                    if os.path.exists(output_name): os.remove(output_name)
        else: st.error("ទម្រង់ SRT មិនត្រឹមត្រូវ")