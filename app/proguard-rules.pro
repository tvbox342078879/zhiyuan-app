# Chaquopy / Python 桥接类保留
-keep class com.chaquo.python.** { *; }
# PlatformAdapter 实现通过 REGISTRY 反射注册，保留实现类
-keep class com.netdisk.app.adapters.** { *; }
# Room 实体
-keep class com.netdisk.app.control.entity.** { *; }
