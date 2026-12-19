# The app keeps what Android reaches by name (activities, the worker, the provider) through the
# manifest and androidx's own rules.
# Ktor reads the JVM's uptime where it has one; Android has no java.lang.management.
-dontwarn java.lang.management.ManagementFactory
-dontwarn java.lang.management.RuntimeMXBean
# kotlin-reflect is left out of Ktor (server/build.gradle.kts). Ktor reaches it only to load a module a config file
# names, to reload one in development mode, and to name a module that is a function reference (methodName's
# KFunction branch): LocalServer's one module is a lambda, named without it, and it names no other.
-dontwarn kotlin.reflect.full.KCallables
-dontwarn kotlin.reflect.full.KClasses
-dontwarn kotlin.reflect.jvm.ReflectJvmMapping
