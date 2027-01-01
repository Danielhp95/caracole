// The phone's local server, in plain Kotlin on the JVM: caracole serve's router and checks, the library page built
// from caracole's own library_assets/ (copied byte for byte at build time), and the routes the page asks.
import org.jetbrains.kotlin.gradle.dsl.JvmTarget

plugins {
    id("org.jetbrains.kotlin.jvm")
    `java-test-fixtures`
}

java {
    sourceCompatibility = JavaVersion.VERSION_17
    targetCompatibility = JavaVersion.VERSION_17
}

kotlin {
    compilerOptions { jvmTarget.set(JvmTarget.JVM_17) }
}

// library_assets/ as caracole has it, on the classpath as caracole/library_assets/: no filtering, no line-end change,
// so a page's hashes are those of the very files Python inlines.
val generatedAssets = layout.buildDirectory.dir("generated/assets")
val copyLibraryAssets by tasks.registering(Sync::class) {
    from("../../src/caracole/library_assets") {
        include("*.js", "*.css", "*.html")
    }
    into(generatedAssets.map { it.dir("caracole/library_assets") })
}
// The Guitar Pro page's scripts and stylesheet (web/guitar_page.py's: textab.js, the text tab's converter, and
// guitar.js), as caracole serve inlines them.
val copyGuitarAssets by tasks.registering(Sync::class) {
    from("../../src/caracole/web") {
        include("guitar.js", "guitar.css", "textab.js", "theme.css")
    }
    into(generatedAssets.map { it.dir("caracole/web") })
}

sourceSets {
    main {
        resources.srcDir(generatedAssets)
    }
}

tasks.processResources { dependsOn(copyLibraryAssets, copyGuitarAssets) }

dependencies {
    api(project(":core"))
    api(project(":viewer"))
    // Ktor without kotlin-reflect, which ktor-server-core brings to load a module a config file names and to reload
    // one (app/proguard-rules.pro says where else it names it): R8 kept a sixth of the app's dex for it, Kotlin's own
    // Reflection asking for its ReflectionFactoryImpl by name. LocalServer's one module is a lambda, and nothing of
    // caracole's reflects beyond `::class.simpleName` (the stdlib's). :server's tests run Ktor without it too.
    implementation("io.ktor:ktor-server-cio:3.3.3") {
        exclude(group = "org.jetbrains.kotlin", module = "kotlin-reflect")
    }

    testImplementation(testFixtures(project(":core")))
    testImplementation("junit:junit:4.13.2")
    testImplementation(kotlin("test-junit"))
    testImplementation("org.jetbrains.kotlinx:kotlinx-coroutines-test:1.10.2")
    testFixturesApi(testFixtures(project(":core")))
    testFixturesApi(testFixtures(project(":viewer")))
    testFixturesImplementation("junit:junit:4.13.2")
}

// The areas :server's tests read: all but the viewer's own (of viewer/, render.jsonl and songbook_pages.jsonl) and
// the auto-chords'.
val conformance: File = file("../../tests/conformance/vectors")
tasks.withType<Test>().configureEach {
    inputs.files(fileTree(conformance) {
        exclude("viewer/**", "harmony/**", "autochords/**", "autochords-sheet/**")
    } + files("$conformance/viewer/render.jsonl", "$conformance/viewer/songbook_pages.jsonl")).withPropertyName("conformance")
        .withPathSensitivity(PathSensitivity.RELATIVE)
    systemProperty("caracole.conformance", conformance.relativeTo(projectDir).path)
}

// The pages' scripts and stylesheets, read by :server's tests whatever the classpath's normalization ignores of them
// (build.gradle.kts): AssemblyTest compares library_assets/'s copies with the files byte for byte, PhoneWordsTest finds
// no swap's words in library_assets/'s and viewer/'s, the pages' policies hash them. An edit to one runs them again.
val pageAssets: File = file("../../src/caracole")
tasks.withType<Test>().configureEach {
    inputs.files(fileTree(pageAssets) {
        include("library_assets/*.js", "library_assets/*.css", "library_assets/*.html", "viewer/*.js", "viewer/*.css",
                "web/guitar.js", "web/guitar.css", "web/textab.js", "web/theme.css")
    }).withPropertyName("pageAssets").withPathSensitivity(PathSensitivity.RELATIVE)
}
