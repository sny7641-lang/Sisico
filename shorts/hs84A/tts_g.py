import json,subprocess,sys
from gtts import gTTS
c=json.load(open('scenes.json'))
tot=0
for i,s in enumerate(c['scenes']):
    raw=f'audio/raw{i+1:02d}.mp3'; out=f'audio/{i+1:02d}.wav'
    gTTS(s.get('tts',s['narration']),lang='ko').save(raw)
    # 1.25배 빠르게, 앞뒤 무음 정리, 음량 정리
    subprocess.run(['ffmpeg','-y','-v','error','-i',raw,'-af','silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse,atempo=1.25,loudnorm=I=-16:TP=-1.5,aresample=44100','-ac','2',out],check=True)
    d=float(subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',out],capture_output=True,text=True).stdout)
    s['audio']=out; s['dur']=round(d+0.45,2); tot+=s['dur']; print(i+1,s['dur'])
json.dump(c,open('scenes.json','w'),ensure_ascii=False,indent=1)
print('total',round(tot,1))
