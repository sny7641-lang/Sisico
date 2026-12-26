#!/usr/bin/env python3
"""Add the home screen search widget to the generated Android project (run after `npx cap add android`)."""
import os, shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
main = os.path.join(ROOT, 'android', 'app', 'src', 'main')
shutil.copytree(os.path.join(ROOT, 'native', 'android'), main, dirs_exist_ok=True)

APP = '''
        <receiver android:name=".SearchWidgetProvider" android:label="@string/search_widget_name" android:exported="false">
            <intent-filter>
                <action android:name="android.appwidget.action.APPWIDGET_UPDATE" />
            </intent-filter>
            <meta-data android:name="android.appwidget.provider" android:resource="@xml/search_widget_info" />
        </receiver>
        <activity android:name=".PopupActivity" android:exported="false" android:theme="@style/SisicoPopup"
            android:taskAffinity="" android:excludeFromRecents="true" />
'''
QUERIES = '''
    <queries>
        <intent>
            <action android:name="android.intent.action.TTS_SERVICE" />
        </intent>
    </queries>
'''
path = os.path.join(main, 'AndroidManifest.xml')
xml = open(path, encoding='utf-8').read()
if '.SearchWidgetProvider' not in xml:
    assert xml.count('</application>') == 1 and xml.count('</manifest>') == 1
    xml = xml.replace('</application>', APP + '    </application>').replace('</manifest>', QUERIES + '</manifest>')
    open(path, 'w', encoding='utf-8').write(xml)
print('widget added to', main)
