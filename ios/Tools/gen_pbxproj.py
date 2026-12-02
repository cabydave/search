"""Vygeneruje SvetDnes.xcodeproj/project.pbxproj (klasický formát, Xcode 15+)."""
import hashlib
import sys

ROOT_FILES = {
    "App": ["SvetDnesApp.swift", "AppConfig.swift"],
    "Model": ["Report.swift"],
    "Data": ["ReportAPI.swift", "ReportStore.swift"],
    "Support": ["Formatting.swift", "DailyReminder.swift", "AppLanguage.swift"],
    "Views": ["DesignSystem.swift", "LiquidGlass.swift", "Mark.swift", "IntroViews.swift", "TodayView.swift", "EventDetailView.swift", "ArchiveView.swift", "SettingsView.swift"],
}
ASSETS = "Resources/Assets.xcassets"


def oid(*parts):
    return hashlib.md5("|".join(parts).encode()).hexdigest()[:24].upper()


P = oid("project"); MAIN = oid("maingroup"); PRODUCTS = oid("products"); APPGRP = oid("appgroup")
APP = oid("product"); TARGET = oid("target")
SRC_PHASE = oid("sources"); RES_PHASE = oid("resources"); FW_PHASE = oid("frameworks")
PCL = oid("pcl"); TCL = oid("tcl")
PDBG = oid("pdbg"); PREL = oid("prel"); TDBG = oid("tdbg"); TREL = oid("trel")
RESGRP = oid("resgroup"); ASSETREF = oid("assetref"); ASSETBF = oid("assetbf")
STRREF = oid("xcstringsref"); STRBF = oid("xcstringsbf")
LANGS = ["en", "Base", "cs", "sk", "pl", "hu", "ro", "de", "fr", "es", "pt-BR", "it", "nl", "sv", "da", "nb", "fi", "ru", "uk", "tr", "el", "ja", "ko", "zh-Hans", "zh-Hant", "ar", "he", "hi", "id", "th", "vi"]

out = []
w = out.append
w("// !$*UTF8*$!\n{\n\tarchiveVersion = 1;\n\tclasses = {\n\t};\n\tobjectVersion = 56;\n\tobjects = {\n")

w("\n/* Begin PBXBuildFile section */\n")
files = []
for grp, names in ROOT_FILES.items():
    for n in names:
        files.append((grp, n, oid("ref", grp, n), oid("bf", grp, n)))
for g, n, ref, bf in files:
    w(f"\t\t{bf} /* {n} in Sources */ = {{isa = PBXBuildFile; fileRef = {ref} /* {n} */; }};\n")
w(f"\t\t{ASSETBF} /* Assets.xcassets in Resources */ = {{isa = PBXBuildFile; fileRef = {ASSETREF} /* Assets.xcassets */; }};\n")
w(f"\t\t{STRBF} /* Localizable.xcstrings in Resources */ = {{isa = PBXBuildFile; fileRef = {STRREF} /* Localizable.xcstrings */; }};\n")
w("/* End PBXBuildFile section */\n")

w("\n/* Begin PBXFileReference section */\n")
w(f"\t\t{APP} /* SvetDnes.app */ = {{isa = PBXFileReference; explicitFileType = wrapper.application; includeInIndex = 0; path = SvetDnes.app; sourceTree = BUILT_PRODUCTS_DIR; }};\n")
for g, n, ref, bf in files:
    w(f"\t\t{ref} /* {n} */ = {{isa = PBXFileReference; lastKnownFileType = sourcecode.swift; path = {n}; sourceTree = \"<group>\"; }};\n")
w(f"\t\t{ASSETREF} /* Assets.xcassets */ = {{isa = PBXFileReference; lastKnownFileType = folder.assetcatalog; path = Assets.xcassets; sourceTree = \"<group>\"; }};\n")
w(f"\t\t{STRREF} /* Localizable.xcstrings */ = {{isa = PBXFileReference; lastKnownFileType = text.json.xcstrings; path = Localizable.xcstrings; sourceTree = \"<group>\"; }};\n")
w("/* End PBXFileReference section */\n")

w(f"\n/* Begin PBXFrameworksBuildPhase section */\n\t\t{FW_PHASE} = {{isa = PBXFrameworksBuildPhase; buildActionMask = 2147483647; files = (); runOnlyForDeploymentPostprocessing = 0; }};\n/* End PBXFrameworksBuildPhase section */\n")

w("\n/* Begin PBXGroup section */\n")
w(f"\t\t{MAIN} = {{isa = PBXGroup; children = ({APPGRP}, {PRODUCTS}); sourceTree = \"<group>\"; }};\n")
w(f"\t\t{PRODUCTS} /* Products */ = {{isa = PBXGroup; children = ({APP}); name = Products; sourceTree = \"<group>\"; }};\n")
subgroups = [oid("grp", g) for g in ROOT_FILES]
w(f"\t\t{APPGRP} /* SvetDnes */ = {{isa = PBXGroup; children = ({', '.join(subgroups + [RESGRP])}); path = SvetDnes; sourceTree = \"<group>\"; }};\n")
for g in ROOT_FILES:
    kids = ", ".join(ref for gg, n, ref, bf in files if gg == g)
    w(f"\t\t{oid('grp', g)} /* {g} */ = {{isa = PBXGroup; children = ({kids}); path = {g}; sourceTree = \"<group>\"; }};\n")
w(f"\t\t{RESGRP} /* Resources */ = {{isa = PBXGroup; children = ({ASSETREF}, {STRREF}); path = Resources; sourceTree = \"<group>\"; }};\n")
w("/* End PBXGroup section */\n")

w("\n/* Begin PBXNativeTarget section */\n")
w(f"\t\t{TARGET} /* SvetDnes */ = {{isa = PBXNativeTarget; buildConfigurationList = {TCL}; buildPhases = ({SRC_PHASE}, {FW_PHASE}, {RES_PHASE}); buildRules = (); dependencies = (); name = SvetDnes; productName = SvetDnes; productReference = {APP}; productType = \"com.apple.product-type.application\"; }};\n")
w("/* End PBXNativeTarget section */\n")

w("\n/* Begin PBXProject section */\n")
w(f"\t\t{P} /* Project object */ = {{isa = PBXProject; attributes = {{BuildIndependentTargetsInParallel = 1; LastSwiftUpdateCheck = 1500; LastUpgradeCheck = 1500; TargetAttributes = {{{TARGET} = {{CreatedOnToolsVersion = 15.0; }}; }}; }}; buildConfigurationList = {PCL}; compatibilityVersion = \"Xcode 14.0\"; developmentRegion = en; hasScannedForEncodings = 0; knownRegions = ({", ".join(chr(34)+l+chr(34) if "-" in l else l for l in LANGS)}); mainGroup = {MAIN}; productRefGroup = {PRODUCTS}; projectDirPath = \"\"; projectRoot = \"\"; targets = ({TARGET}); }};\n")
w("/* End PBXProject section */\n")

w(f"\n/* Begin PBXResourcesBuildPhase section */\n\t\t{RES_PHASE} = {{isa = PBXResourcesBuildPhase; buildActionMask = 2147483647; files = ({ASSETBF}, {STRBF}); runOnlyForDeploymentPostprocessing = 0; }};\n/* End PBXResourcesBuildPhase section */\n")
w(f"\n/* Begin PBXSourcesBuildPhase section */\n\t\t{SRC_PHASE} = {{isa = PBXSourcesBuildPhase; buildActionMask = 2147483647; files = ({', '.join(bf for g, n, ref, bf in files)}); runOnlyForDeploymentPostprocessing = 0; }};\n/* End PBXSourcesBuildPhase section */\n")

common_proj = (
    "ALWAYS_SEARCH_USER_PATHS = NO; CLANG_ENABLE_MODULES = YES; CLANG_ENABLE_OBJC_ARC = YES; "
    "ENABLE_STRICT_OBJC_MSGSEND = YES; ENABLE_USER_SCRIPT_SANDBOXING = YES; GCC_NO_COMMON_BLOCKS = YES; "
    "IPHONEOS_DEPLOYMENT_TARGET = 17.0; SDKROOT = iphoneos; SWIFT_VERSION = 5.0; "
)
target_common = (
    "ASSETCATALOG_COMPILER_APPICON_NAME = AppIcon; ASSETCATALOG_COMPILER_GLOBAL_ACCENT_COLOR_NAME = AccentColor; "
    "CODE_SIGN_STYLE = Automatic; DEVELOPMENT_TEAM = AKN6X6J6TD; CURRENT_PROJECT_VERSION = 1; ENABLE_PREVIEWS = YES; GENERATE_INFOPLIST_FILE = YES; "
    "INFOPLIST_KEY_CFBundleDisplayName = \"Svět dnes\"; INFOPLIST_KEY_ITSAppUsesNonExemptEncryption = NO; "
    "INFOPLIST_KEY_UIApplicationSceneManifest_Generation = YES; INFOPLIST_KEY_UILaunchScreen_Generation = YES; "
    "INFOPLIST_KEY_UISupportedInterfaceOrientations = UIInterfaceOrientationPortrait; "
    "LD_RUNPATH_SEARCH_PATHS = (\"$(inherited)\", \"@executable_path/Frameworks\"); MARKETING_VERSION = 1.0; "
    "PRODUCT_BUNDLE_IDENTIFIER = cz.bedigit.svetdnes; PRODUCT_NAME = \"$(TARGET_NAME)\"; "
    "SWIFT_EMIT_LOC_STRINGS = YES; LOCALIZATION_PREFERS_STRING_CATALOGS = YES; TARGETED_DEVICE_FAMILY = 1; "
)
w("\n/* Begin XCBuildConfiguration section */\n")
w(f"\t\t{PDBG} /* Debug */ = {{isa = XCBuildConfiguration; buildSettings = {{{common_proj}DEBUG_INFORMATION_FORMAT = dwarf; ENABLE_TESTABILITY = YES; GCC_OPTIMIZATION_LEVEL = 0; ONLY_ACTIVE_ARCH = YES; SWIFT_ACTIVE_COMPILATION_CONDITIONS = \"DEBUG $(inherited)\"; SWIFT_OPTIMIZATION_LEVEL = \"-Onone\"; }}; name = Debug; }};\n")
w(f"\t\t{PREL} /* Release */ = {{isa = XCBuildConfiguration; buildSettings = {{{common_proj}DEBUG_INFORMATION_FORMAT = \"dwarf-with-dsym\"; ENABLE_NS_ASSERTIONS = NO; SWIFT_COMPILATION_MODE = wholemodule; VALIDATE_PRODUCT = YES; }}; name = Release; }};\n")
w(f"\t\t{TDBG} /* Debug */ = {{isa = XCBuildConfiguration; buildSettings = {{{target_common}}}; name = Debug; }};\n")
w(f"\t\t{TREL} /* Release */ = {{isa = XCBuildConfiguration; buildSettings = {{{target_common}}}; name = Release; }};\n")
w("/* End XCBuildConfiguration section */\n")

w("\n/* Begin XCConfigurationList section */\n")
w(f"\t\t{PCL} = {{isa = XCConfigurationList; buildConfigurations = ({PDBG}, {PREL}); defaultConfigurationIsVisible = 0; defaultConfigurationName = Release; }};\n")
w(f"\t\t{TCL} = {{isa = XCConfigurationList; buildConfigurations = ({TDBG}, {TREL}); defaultConfigurationIsVisible = 0; defaultConfigurationName = Release; }};\n")
w("/* End XCConfigurationList section */\n")

w(f"\t}};\n\trootObject = {P} /* Project object */;\n}}\n")
sys.stdout.write("".join(out))
