// The versions every module builds with. The SDK's (compileSdk, build tools) are flake.nix's too.
plugins {
    id("com.android.application") version "8.13.2" apply false
    id("com.android.library") version "8.13.2" apply false
    id("org.jetbrains.kotlin.android") version "2.2.21" apply false
    id("org.jetbrains.kotlin.jvm") version "2.2.21" apply false
    id("org.jetbrains.kotlin.plugin.serialization") version "2.2.21" apply false
}

// What every module's tests share:
// - no test reaches the network: caracole.network=loopback, under which core.http.RealTransport refuses any host but
//   loopback and the emulator's 10.0.2.2 (AGENTS.md, "How work is done here");
// - caracole.fixtures, tests/fixtures/ (but the Python suite's browser fixtures, textab/), which a corpus record names in place of a fixture's bytes (Corpus.fixture);
// - the test JVMs in UTC (user.timezone), the zone the corpus says a zone's times in where a record names none (a
//   card's day looked, tests/test_conformance_cards.py), whatever this machine's;
// - four test JVMs a module, each test class in one;
// - a path a test reads given relative to its module, the test JVM's working folder, and its files as an input by
//   their relative paths: the same in every worktree, so the build cache gives one worktree another's results;
// - a class named *Bench is a benchmark: never in `test`, only in the gated `bench` task of each JVM module (a 3 GiB
//   heap, one fork): `nix develop ./android -c gradle -p android bench`.
//
// The stylesheets and scripts the pages inline (viewer/'s, library_assets/'s, web/'s Guitar Pro page's), copied onto
// the classpath byte for byte, are ignored there: the corpus masks them out of every page it holds
// (tests/conformance/README.md), so a CSS or JS edit leaves the test tasks of the modules that only build pages up to
// date. The tests that read them as files (:server's AssemblyTest and PhoneWordsTest, :viewer's ViewerAssetsTest and
// PhoneRenderTest) declare the source folders as inputs of their modules' test tasks, which an edit runs again.
// Never in :app: a project's normalization holds for its packaging tasks too, which then took an edited script for the
// old one and left it out of the APK (1.8.0's, as released). app/build.gradle.kts' checkApkPages looks at each APK.
val fixtures: File = file("../tests/fixtures")
subprojects {
    if (name != "app") normalization {
        runtimeClasspath {
            for (folder in listOf("viewer", "library_assets", "web")) {
                ignore("caracole/$folder/*.css")
                ignore("caracole/$folder/*.js")
            }
        }
    }
    tasks.withType<Test>().configureEach {
        systemProperty("caracole.network", "loopback")
        systemProperty("user.timezone", "UTC")
        // the Python suite's own browser fixtures (textab/) are no Kotlin test's
        inputs.files(fileTree(fixtures) { exclude("textab/**") }).withPropertyName("fixtures")
            .withPathSensitivity(PathSensitivity.RELATIVE)
        systemProperty("caracole.fixtures", fixtures.relativeTo(projectDir).path)
        if (name != "bench") {
            exclude("**/*Bench.class", "**/*Bench$*.class")
            maxParallelForks = 4
        }
    }
    plugins.withId("org.jetbrains.kotlin.jvm") {
        val sourceSets = extensions.getByType<SourceSetContainer>()
        tasks.register<Test>("bench") {
            description = "The *Bench classes: benchmarks over big data sets, run only when asked."
            group = "verification"
            testClassesDirs = sourceSets.getByName("test").output.classesDirs
            classpath = sourceSets.getByName("test").runtimeClasspath
            include("**/*Bench.class")
            maxHeapSize = "3g"
            maxParallelForks = 1
            outputs.upToDateWhen { false }
            testLogging { events("passed", "skipped", "failed") }
        }
    }
}
