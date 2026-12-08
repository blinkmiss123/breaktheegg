[app]

# (str) Title of your application
title = Break The Egg

# (str) Package name
package.name = breaktheegg

# (str) Package domain (needed for android/ios packaging)
package.domain = org.syntaxsolutions

# (str) Source code where the main.py live
source.dir = .

# (list) Source files to include (let empty to include all the files)
source.include_exts = py,png,jpg,kv,atlas,json,ttf,mp3,wav

# (list) List of inclusions using pattern matching
source.include_patterns = assets/*,assets/*/*

# (str) Application versioning (method 1)
version = 1.0.0

# (list) Application requirements
# comma separated e.g. requirements = sqlite3,kivy
requirements = python3,kivy,pillow

# (str) Presplash of the application
#presplash.filename = %(source.dir)s/assets/ui/bgstart.png

# (str) Icon of the application
icon.filename = %(source.dir)s/assets/egg/1.png

# (str) Supported orientation (one of landscape, sensorLandscape, portrait or all)
orientation = portrait

# (bool) Indicate if the application should be fullscreen or not
fullscreen = 1

# (list) Permissions
android.permissions = INTERNET

# (int) Target Android API, should be as high as possible.
android.api = 33

# (str) Android build tools version to use
android.build_tools_version = 33.0.2

# (int) Minimum API your APK will support.
android.minapi = 21

# (list) The Android archs to build for, choices: armeabi-v7a, arm64-v8a, x86, x86_64
android.archs = arm64-v8a, armeabi-v7a

# (bool) allows backup android
android.allow_backup = True

[buildozer]

# (int) Log level (0 = error only, 1 = info, 2 = debug (with command output))
log_level = 2

# (int) Display warning if buildozer is run as root (0 = False, 1 = True)
warn_on_root = 1
