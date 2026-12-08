
[app]

# Application information
title = Break The Egg
package.name = breaktheegg
package.domain = org.syntaxsolutions
version = 1.0.0

# Source directory
source.dir = .

# Included files
source.include_exts = py,png,jpg,jpeg,kv,atlas,json,ttf,otf,mp3,wav,ogg

# Assets
source.include_patterns = assets/*,assets/*/*,assets/*/*/*

# Excluded directories
source.exclude_dirs = .git,.github,.buildozer,bin,__pycache__,venv,.venv

# Python requirements
requirements = python3,kivy,pillow

# Application icon
icon.filename = %(source.dir)s/assets/egg/1.png

# Presplash
# presplash.filename = %(source.dir)s/assets/ui/bgstart.png

# Screen
orientation = portrait
fullscreen = 1

# Permissions
android.permissions = INTERNET

# Android SDK
android.api = 33
android.minapi = 23
android.ndk_api = 23

# Build tools
android.build_tools_version = 33.0.2

# SDK configuration
android.skip_update = False
android.accept_sdk_license = True

# Architectures
android.archs = arm64-v8a, armeabi-v7a

# Backup
android.allow_backup = True

# Bootstrap
p4a.bootstrap = sdl2

# Android logging
android.logcat_filters = *:S python:D


[buildozer]

# Logging
log_level = 2

# Root warning
warn_on_root = 1
