"""Black-box emulator navigation against the compiled APK; no fake accounts/posts."""
import subprocess, time, xml.etree.ElementTree as ET, re

def adb(*args):return subprocess.check_output(['adb',*args],text=True,timeout=30)
def tree():
    adb('shell','uiautomator','dump','/sdcard/ub-layout.xml');return ET.fromstring(adb('shell','cat','/sdcard/ub-layout.xml'))
def visible(label):
    for attempt in range(4):
        r=tree();match=next((n for n in r.iter('node') if n.get('text')==label or n.get('content-desc')==label or n.get('content-desc')==label+', selected'),None)
        if match is not None:return match
        time.sleep(1)
    raise AssertionError('UI label missing: '+label)
def tap(label):
    n=visible(label);b=list(map(int,re.findall(r'\d+',n.get('bounds',''))));adb('shell','input','tap',str((b[0]+b[2])//2),str((b[1]+b[3])//2));time.sleep(1)

adb('shell','am','force-stop','com.uploadbench.mobile');print(adb('shell','am','start','-W','-n','com.uploadbench.mobile/.MainActivity'))
visible('Create a post');tap('Queue');visible('Publishing queue');tap('Analytics');visible('Analytics');visible('Refresh public post');tap('Settings');visible('Settings');tap('Projects');visible('Projects');tap('Compose');visible('Create a post');print('PASS emulator installed APK and navigated Compose, Queue, Analytics, Settings and Projects. No social accounts or apps used.')
