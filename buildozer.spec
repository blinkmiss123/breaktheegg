
[app]

# Application information
title = Break The Egg
package.name = breaktheegg
package.domain = org.syntaxsolutions
version = 1.0.0

# Source directory
source.dir = .

# Files included in APK
source.include_exts = py,png,jpg,jpeg,kv,atlas,json,ttf,otf,mp3,wav,ogg

# Assets
source.include_patterns = assets/*,assets/*/*,assets/*/*/*

# Exclude unnecessary files
source.exclude_dirs = .git,.github,.buildozer,bin,__pycache__,venv,.venv

# Python requirements
requirements = python3,kivy,pillow

# Application icon
icon.filename = %(source.dir)s/assets/egg/1.png

# Presplash
# presplash.filename = %(source.dir)s/assets/ui/bgstart.png

# Screen orientation
orientation = portrait
fullscreen = 1

# Android permissions
android.permissions = INTERNET

# Android SDK configuration
android.api = 33
android.minapi = 23
android.ndk_api = 23

# Android Build Tools
android.build_tools_version = 33.0.2

# Android architectures
android.archs = arm64-v8a, armeabi-v7a

# Android backup
android.allow_backup = True

# Android application theme
android.private_storage = True

# Android logging
android.logcat_filters = *:S python:D

# Build configuration
p4a.bootstrap = sdl2

[buildozer]

# Buildozer logging
log_level = 2

# Root warning
warn_on_root = 1
