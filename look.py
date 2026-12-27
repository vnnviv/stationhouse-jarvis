import base64, subprocess, threading, time, sys
from stationhouse_jarvis import desktop
def snap(n):
    subprocess.run(["powershell","-NoProfile","-Command",f"Add-Type -AssemblyName System.Windows.Forms,System.Drawing; $b=[Windows.Forms.Screen]::PrimaryScreen.Bounds; $i=New-Object Drawing.Bitmap $b.Width,$b.Height; $g=[Drawing.Graphics]::FromImage($i); $g.CopyFromScreen(0,0,0,0,$i.Size); $i.Save('{n}.png')"],check=True)
    from PIL import Image
    Image.open(f"{n}.png").convert("RGB").save(f"{n}.jpg",quality=88)
    s=base64.b64encode(open(f"{n}.jpg","rb").read()).decode()
    print(f"@@{n} start"); [print("@@"+s[i:i+3000]) for i in range(0,len(s),3000)]; print(f"@@{n} end",flush=True)
subprocess.run(["powershell","-NoProfile","-Command","(New-Object -ComObject Shell.Application).MinimizeAll()"]); time.sleep(2)
B={"x":.33,"y":.945,"w":.21,"h":.045}
o=desktop.Helper("overlay.ps1"); desktop.click_through(o.process.pid)
L={"title":"Start a task","items":[["Open Tasks","done"],["Pick one that suits you","now"],["Read what it asks for","todo"],["Claim it yourself","todo"]]}
o.send(state="talking",label="Answering you",reply="This sample task asks you to compare two baselines on the same data, and to say which one wins and by how much.",mark=B); time.sleep(1.5); snap("answer")
o.send(guiding=True,state="talking",label="Showing you around \u00b7 step 2 of 4 \u00b7 say stop to leave",reply="Here is the list of tasks. Pick one, and I'll open it with you.",mark=B,list=L); time.sleep(1.5); snap("guide")
o.send(guiding=False,state="ready",reply="",unlist=True,unmark=True); time.sleep(1)
b=desktop.Helper("type.ps1")
def ask(**k):
    t=threading.Thread(target=lambda:print("answer",b.ask(**k)),daemon=True); t.start()
ask(do="confirm",title="Let Jarvis use this computer?",detail="Sample text. Jarvis would press buttons and type your words when you ask it to. It never types passwords and never pays for anything.",yes="Allow"); time.sleep(3); snap("card"); b.close()
b=desktop.Helper("type.ps1"); ask(do="type"); time.sleep(3); snap("bar"); b.close(); o.close()
