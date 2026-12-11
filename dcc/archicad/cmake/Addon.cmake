# Das Archicad-Bundle. Aufbau nach dem DevKit-Beispiel (`Examples/*/CMakeLists.txt`)
# und nach dem gisloader-Add-on des Nutzers — aber nur das Gerüst: kein
# eingebetteter Browser, kein Importweg.

set (AC_ADDON_NAME "rendertaxi" CACHE STRING "Add-On name.")
set (AC_ADDON_LANGUAGE "INT" CACHE STRING "Add-On language code.")

message (STATUS "Archicad DevKit: ${AC_API_DEVKIT_DIR}")

# **Die Archicad-Hauptversionen dieses Add-ons** (RTX-A-014) — die eine Liste. Dieselben Quellen
# bauen für jede; welche gebaut wird, entscheidet das DevKit unter `AC_API_DEVKIT_DIR` (ein Add-on
# läuft nur in der Hauptversion seines DevKit). Aus dieser Zeile lesen die Seite „Plugins“
# (`tests/architecture/plugin-tested-versions.test.ts`), die CI-Matrix
# (`.github/workflows/archicad-windows.yml`, `tests/architecture/archicad-versions.test.ts`)
# und `scripts/pack.sh` des Spiegels.
set (RTX_ARCHICAD_VERSIONS 28 30)

# Wahlweise die verlangte Hauptversion (`scripts/build.sh 30`): passt das DevKit nicht dazu, bricht
# der Bau ab, statt still für eine andere Version zu bauen.
set (RTX_ARCHICAD_VERSION "" CACHE STRING "Verlangte Archicad-Hauptversion; leer = die des DevKit.")

file (READ "${AC_API_DEVKIT_DIR}/Support/Inc/ACAPinc.h" ACAPIncContent)
string (REGEX MATCHALL "#define[ \t]+ServerMainVers_([0-9][0-9])" VersionList ${ACAPIncContent})
set (ARCHICAD_VERSION ${CMAKE_MATCH_1})
message (STATUS "Archicad-Hauptversion des DevKit: ${ARCHICAD_VERSION}")
if (NOT ARCHICAD_VERSION IN_LIST RTX_ARCHICAD_VERSIONS)
	message (FATAL_ERROR
		"Dieses Add-On wird für Archicad ${RTX_ARCHICAD_VERSIONS} gebaut. Das DevKit unter "
		"${AC_API_DEVKIT_DIR} ist für ${ARCHICAD_VERSION}. Graphisoft lädt kein Add-On, das gegen "
		"ein anderes DevKit gebaut wurde.")
endif ()
if (NOT RTX_ARCHICAD_VERSION STREQUAL "" AND NOT RTX_ARCHICAD_VERSION STREQUAL ARCHICAD_VERSION)
	message (FATAL_ERROR
		"Verlangt ist Archicad ${RTX_ARCHICAD_VERSION}, das DevKit unter ${AC_API_DEVKIT_DIR} ist "
		"aber für ${ARCHICAD_VERSION}. AC_API_DEVKIT_DIR_${RTX_ARCHICAD_VERSION} prüfen.")
endif ()

set (AddOnSourcesFolder "${CMAKE_CURRENT_LIST_DIR}/../src")
set (AddOnResourcesFolder "${CMAKE_CURRENT_LIST_DIR}/..")
set (ResourceObjectsDir "${CMAKE_BINARY_DIR}/ResourceObjects")

# --- Abweichungen je DevKit: die eine Stelle (RTX-A-014) ---------------------
#
# Was DevKit 30 anders verlangt als DevKit 28, steht hier. Abgeglichen am 11.12.2026 gegen
# DevKit 28.4001 und 30.3000 (WIN und MAC): alle 43 verwendeten `ACAPI_`-Aufrufe sind
# unverändert, die Unterschiede liegen im Bauweg — mit **einer** Ausnahme in den Quellen:
#
#   Erscheinung      28: `DG::Panel::GetAppearanceType ()` gegen `DarkAppearance`.
#                    30: Beides fehlt; an seiner Stelle
#                    `DG::AppearanceManager::GetApplicationAppearanceMode ()` gegen
#                    `DG::AppearanceMode::Dark` (Review F-01, erst der Windows-Lauf zeigte es).
#                    Die einzige Weiche im Quelltext, `RendertaxiPalette::UpdatePaletteIcon`,
#                    über `RTX_ARCHICAD_MAJOR` (unten gesetzt).
#   C++-Standard     28: C++17. 30: C++20 (Graphisoft `CMakeCommon.cmake`: ab 29 `cxx_std_20`).
#   Toolset          28: v142. 30: v143 (`Definitions.hpp` bricht sonst mit #error ab) — wird im
#                    Workflow je Version gesetzt (`-T`), nicht hier.
#   macOS-Ziel       28: 13.0 (CMakeLists.txt). 30: 14.1 (`LSMinimumSystemVersion` von GSRoot).
#   Ressourcen       28: `Support/Tools/CompileResources.py` (sechs Argumente); die .rc2 in
#                    `RFIX.win` bindet die erzeugten `.grc.rc2` selbst ein.
#                    30: Das Skript liegt nicht mehr unter `Support/Tools`, sondern in jedem
#                    Beispiel unter `Examples/*/Tools/` (alle gleich), nimmt zehn Argumente und
#                    den Ordner `Support` als DevKit; es bindet die erzeugten `.grc.rc2` selbst
#                    vor die .rc2 aus `RFIX.win`. Die Datei `rtx-devkit-includes-grc.rc2` in
#                    `ResourceObjects` sagt `RFIX.win/rendertaxi.rc2`, dass sie es nicht noch
#                    einmal tun darf (sonst doppelte Ressourcen).
#   MDID             unverändert (die Kennung ist nicht an die Hauptversion gebunden).
set (RtxDevKitIncludesGrc OFF)
if (ARCHICAD_VERSION STREQUAL "28")
	set (RtxCxxStandard cxx_std_17)
	set (RtxMacDeploymentTarget "")
	set (RtxResourceScript "${AC_API_DEVKIT_DIR}/Support/Tools/CompileResources.py")
	set (RtxResourceArgs "${AC_ADDON_LANGUAGE}" "${AC_API_DEVKIT_DIR}")
else ()
	set (RtxCxxStandard cxx_std_20)
	set (RtxMacDeploymentTarget 14.1)
	file (GLOB RtxResourceScripts "${AC_API_DEVKIT_DIR}/Examples/*/Tools/CompileResources.py")
	list (SORT RtxResourceScripts)
	list (LENGTH RtxResourceScripts RtxResourceScriptCount)
	if (RtxResourceScriptCount EQUAL 0)
		message (FATAL_ERROR "Kein Examples/*/Tools/CompileResources.py im DevKit unter ${AC_API_DEVKIT_DIR}.")
	endif ()
	list (GET RtxResourceScripts 0 RtxResourceScript)
	# Die Buildnummer des DevKit (30.3000 → 3000): WIN nennt sie in VersionAndBuildNumber.txt,
	# MAC in der Info.plist von GSRoot. Das Skript wählt danach die Argumente für ResConv.
	set (RtxDevKitBuild "")
	if (EXISTS "${AC_API_DEVKIT_DIR}/VersionAndBuildNumber.txt")
		file (STRINGS "${AC_API_DEVKIT_DIR}/VersionAndBuildNumber.txt" RtxBuildLine REGEX "AC_BUILD_NUMBER")
		string (REGEX MATCH "\"([0-9]+)\"" RtxUnused "${RtxBuildLine}")
		set (RtxDevKitBuild "${CMAKE_MATCH_1}")
	elseif (EXISTS "${AC_API_DEVKIT_DIR}/Support/Frameworks/GSRoot.framework/Versions/A/Resources/Info.plist")
		file (READ "${AC_API_DEVKIT_DIR}/Support/Frameworks/GSRoot.framework/Versions/A/Resources/Info.plist" RtxPlist)
		string (REGEX MATCH "GSBuildNum[^0-9]+([0-9]+)" RtxUnused "${RtxPlist}")
		set (RtxDevKitBuild "${CMAKE_MATCH_1}")
	endif ()
	if (RtxDevKitBuild STREQUAL "")
		message (FATAL_ERROR "Buildnummer des DevKit unter ${AC_API_DEVKIT_DIR} nicht lesbar.")
	endif ()
	message (STATUS "Buildnummer des DevKit: ${RtxDevKitBuild}")
	set (RtxResourceArgs "${AC_ADDON_NAME}" "${AC_ADDON_LANGUAGE}" "${AC_ADDON_LANGUAGE}"
		"${ARCHICAD_VERSION}" "${RtxDevKitBuild}" "${AC_API_DEVKIT_DIR}/Support")
	set (RtxDevKitIncludesGrc ON)
endif ()
if (NOT EXISTS "${RtxResourceScript}")
	message (FATAL_ERROR "Ressourcenübersetzer fehlt: ${RtxResourceScript}")
endif ()

# Der Python-Interpreter für den Ressourcenübersetzer, einmal beim Konfigurieren aufgelöst und
# mit vollem Pfad in den Build geschrieben — nicht `python3` aus dem PATH der Xcode-Bauumgebung
# (dort /usr/bin/python3 = 3.9). Der Übersetzer aus DevKit 30 (JsonToGrcConverter) schreibt
# `str | list` und braucht Python ≥ 3.10; der aus DevKit 28 läuft auch mit dem Systempython,
# darum gilt die Mindestversion nur für 30. PATH vor Registry (Windows: setup-python der CI) und
# vor Frameworks (macOS). Override: `-DPython3_EXECUTABLE=…` bzw. `RTX_PYTHON` in scripts/build.sh.
if (ARCHICAD_VERSION STREQUAL "28")
	set (RtxPythonMinVersion "")
else ()
	set (RtxPythonMinVersion 3.10)
endif ()
set (Python3_FIND_REGISTRY LAST)
set (Python3_FIND_FRAMEWORK LAST)
find_package (Python3 ${RtxPythonMinVersion} COMPONENTS Interpreter)
if (NOT Python3_Interpreter_FOUND)
	if (RtxPythonMinVersion STREQUAL "")
		set (RtxPythonNeed "Python 3")
	else ()
		set (RtxPythonNeed "Python ≥ ${RtxPythonMinVersion}")
	endif ()
	if (Python3_EXECUTABLE)
		set (RtxPythonSeen " (genannt war ${Python3_EXECUTABLE}, passt nicht)")
	else ()
		set (RtxPythonSeen "")
	endif ()
	message (FATAL_ERROR
		"Archicad ${ARCHICAD_VERSION} braucht zum Übersetzen der Ressourcen (${RtxResourceScript}) "
		"${RtxPythonNeed}; keines gefunden${RtxPythonSeen}. Einen passenden Interpreter installieren (etwa "
		"`brew install python@3.12`) oder ihn nennen: `RTX_PYTHON=/pfad/zu/python3 scripts/build.sh "
		"${ARCHICAD_VERSION}` bzw. `-DPython3_EXECUTABLE=/pfad/zu/python3`.")
endif ()
message (STATUS "Python für die Ressourcen: ${Python3_EXECUTABLE} (${Python3_VERSION})")
# ----------------------------------------------------------------------------

# Die Fassung für Info.plist (macOS): aus `src/Version.hpp`, der einen Quelle.
file (STRINGS "${AddOnSourcesFolder}/Version.hpp" RtxVersionLine REGEX "^#define RTX_ADDON_VERSION ")
string (REGEX MATCH "[0-9]+\\.[0-9]+\\.[0-9]+" RTX_ADDON_VERSION "${RtxVersionLine}")

if (WIN32)
	add_definitions (-DUNICODE -D_UNICODE -D_ITERATOR_DEBUG_LEVEL=0 -DGS_WIN)
else ()
	add_definitions (-Dmacintosh=1 -DGS_MAC)
endif ()
add_definitions (-DACExtension)

if (WIN32)
	file (GLOB AddOnResourceFiles
		${AddOnResourcesFolder}/R${AC_ADDON_LANGUAGE}/*.grc
		${AddOnResourcesFolder}/RFIX/*.grc
		${AddOnResourcesFolder}/RFIX.win/*.rc2
	)
else ()
	file (GLOB AddOnResourceFiles
		${AddOnResourcesFolder}/R${AC_ADDON_LANGUAGE}/*.grc
		${AddOnResourcesFolder}/RFIX/*.grc
		${AddOnResourcesFolder}/RFIX.mac/*.plist
	)
endif ()

add_custom_target (AddOnResources ALL
	DEPENDS "${ResourceObjectsDir}/AddOnResources.stamp"
	SOURCES ${AddOnResourceFiles}
)

get_filename_component (AddOnSourcesFolderAbsolute "${AddOnSourcesFolder}" ABSOLUTE)
get_filename_component (AddOnResourcesFolderAbsolute "${AddOnResourcesFolder}" ABSOLUTE)

if (WIN32)
	# Unter Windows übersetzt `CompileResources.py` die .grc über ResConv zu
	# .rc2 und bindet sie mit `RFIX.win/rendertaxi.rc2` zu einer .res, die der
	# Linker in die .apx aufnimmt (Muster: gisloader-Add-on). Skript und
	# Argumente je DevKit stehen oben unter „Abweichungen je DevKit“.
	if (RtxDevKitIncludesGrc)
		file (WRITE "${ResourceObjectsDir}/rtx-devkit-includes-grc.rc2"
			"/* Von cmake/Addon.cmake (RTX-A-014): das DevKit bindet die .grc.rc2 selbst ein. */\n"
			"#define RTX_DEVKIT_INCLUDES_GRC 1\n")
	endif ()
	add_custom_command (
		OUTPUT "${ResourceObjectsDir}/AddOnResources.stamp"
		DEPENDS ${AddOnResourceFiles}
		COMMENT "Ressourcen übersetzen…"
		COMMAND ${CMAKE_COMMAND} -E make_directory "${ResourceObjectsDir}"
		COMMAND "${Python3_EXECUTABLE}" "${RtxResourceScript}" ${RtxResourceArgs}
			"${AddOnSourcesFolderAbsolute}" "${AddOnResourcesFolderAbsolute}"
			"${ResourceObjectsDir}" "${ResourceObjectsDir}/${AC_ADDON_NAME}.res"
		COMMAND ${CMAKE_COMMAND} -E touch "${ResourceObjectsDir}/AddOnResources.stamp"
	)
else ()
	add_custom_command (
		OUTPUT "${ResourceObjectsDir}/AddOnResources.stamp"
		DEPENDS ${AddOnResourceFiles}
		COMMENT "Ressourcen übersetzen…"
		COMMAND ${CMAKE_COMMAND} -E make_directory "${ResourceObjectsDir}"
		COMMAND "${Python3_EXECUTABLE}" "${RtxResourceScript}" ${RtxResourceArgs}
			"${AddOnSourcesFolderAbsolute}" "${AddOnResourcesFolderAbsolute}"
			"${ResourceObjectsDir}"
			"${CMAKE_BINARY_DIR}/$<CONFIG>/${AC_ADDON_NAME}.bundle/Contents/Resources"
		COMMAND ${CMAKE_COMMAND} -E copy "${AC_API_DEVKIT_DIR}/Support/Inc/PkgInfo"
			"${CMAKE_BINARY_DIR}/$<CONFIG>/${AC_ADDON_NAME}.bundle/Contents/PkgInfo"
		COMMAND ${CMAKE_COMMAND} -E touch "${ResourceObjectsDir}/AddOnResources.stamp"
	)
endif ()

file (GLOB AddOnHeaderFiles ${AddOnSourcesFolder}/*.hpp ${AddOnSourcesFolder}/*.h)
file (GLOB AddOnSourceFiles ${AddOnSourcesFolder}/*.cpp)

# Messauftrag Archicad-Modellweg (RTX-A-010, #256): Prototyp eines GLB-Schreibers.
# Nur mit `-DRTX_SPIKE_MODEL_GLB=ON`; das veröffentlichte Add-on (build.sh, CI,
# dist.sh) enthält ihn nicht. Siehe `spike/model-glb/README.md`.
option (RTX_SPIKE_MODEL_GLB "Prototyp des GLB-Schreibers einbauen (nur für den Messauftrag #256)" OFF)
if (RTX_SPIKE_MODEL_GLB)
	file (GLOB RtxSpikeFiles
		${CMAKE_CURRENT_LIST_DIR}/../spike/model-glb/*.hpp
		${CMAKE_CURRENT_LIST_DIR}/../spike/model-glb/GlbWriter.cpp
		${CMAKE_CURRENT_LIST_DIR}/../spike/model-glb/ModelGlbSpike.cpp
	)
	list (APPEND AddOnSourceFiles ${RtxSpikeFiles})
	message (STATUS "Messauftrag #256: Prototyp des GLB-Schreibers ist eingebaut.")
endif ()
source_group ("Sources" FILES ${AddOnHeaderFiles} ${AddOnSourceFiles})

if (WIN32)
	add_library (AddOn SHARED ${AddOnHeaderFiles} ${AddOnSourceFiles})
	set_target_properties (AddOn PROPERTIES OUTPUT_NAME ${AC_ADDON_NAME})
	set_target_properties (AddOn PROPERTIES SUFFIX ".apx")
	target_link_options (AddOn PUBLIC "${ResourceObjectsDir}/${AC_ADDON_NAME}.res")
	target_link_options (AddOn PUBLIC /export:GetExportedFuncAddrs,@1 /export:SetImportedFuncAddrs,@2)
else ()
	add_library (AddOn MODULE ${AddOnHeaderFiles} ${AddOnSourceFiles})
	set_target_properties (AddOn PROPERTIES OUTPUT_NAME ${AC_ADDON_NAME})
	set_target_properties (AddOn PROPERTIES BUNDLE TRUE)
	set_target_properties (AddOn PROPERTIES
		MACOSX_BUNDLE_INFO_PLIST "${AddOnResourcesFolderAbsolute}/RFIX.mac/Info.plist")
	set_target_properties (AddOn PROPERTIES LIBRARY_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/$<CONFIG>")
endif ()

target_include_directories (AddOn PUBLIC
	${AddOnSourcesFolder}
	${AC_API_DEVKIT_DIR}/Support/Inc
)

if (WIN32)
	target_link_libraries (AddOn
		"${AC_API_DEVKIT_DIR}/Support/Lib/ACAP_STAT.lib"
		rtxcore
	)
else ()
	find_library (CocoaFramework Cocoa)
	target_link_libraries (AddOn
		"${AC_API_DEVKIT_DIR}/Support/Lib/libACAP_STAT.a"
		${CocoaFramework}
		rtxcore
	)
endif ()

target_compile_features (AddOn PUBLIC ${RtxCxxStandard})
# Die Hauptversion, für die gebaut wurde: „Über“ und Fuß der Palette nennen sie (RTX-A-014).
target_compile_definitions (AddOn PRIVATE RTX_ARCHICAD_TARGET="${ARCHICAD_VERSION}"
	RTX_ARCHICAD_MAJOR=${ARCHICAD_VERSION})
if (APPLE AND NOT RtxMacDeploymentTarget STREQUAL "")
	set_target_properties (AddOn PROPERTIES XCODE_ATTRIBUTE_MACOSX_DEPLOYMENT_TARGET ${RtxMacDeploymentTarget})
endif ()
# Der Git-Stand für „Über" und den Fuß der Palette (#281). Leer heißt
# Entwicklungsbuild; `Version.hpp` setzt dann den Vorgabewert.
set (RTX_BUILD_COMMIT "" CACHE STRING "Git-Stand des Builds (CI und scripts/build.sh).")
if (RTX_SPIKE_MODEL_GLB)
	target_compile_definitions (AddOn PRIVATE RTX_SPIKE_MODEL_GLB=1)
endif ()
if (RTX_BUILD_COMMIT MATCHES "^[0-9a-f]+(-dirty)?$")
	target_compile_definitions (AddOn PRIVATE RTX_BUILD_COMMIT="${RTX_BUILD_COMMIT}")
	message (STATUS "Build-Kennung: ${RTX_BUILD_COMMIT}")
elseif (NOT RTX_BUILD_COMMIT STREQUAL "")
	message (WARNING "RTX_BUILD_COMMIT ist kein Git-Hash und wird nicht übernommen: ${RTX_BUILD_COMMIT}")
endif ()
target_compile_options (AddOn PUBLIC "$<$<CONFIG:Debug>:-DDEBUG>")
if (WIN32)
	# Warnungssatz des DevKit-Beispiels für MSVC; `/Zc:wchar_t-` verlangen die
	# Graphisoft-Header (GS::UniChar).
	target_compile_options (AddOn PUBLIC /W3 /WX /wd4996 /Zc:wchar_t- /utf-8)
else ()
	# Warnungssatz des DevKit-Beispiels: die Graphisoft-Header lösen ohne diese
	# Ausnahmen Warnungen aus, die mit -Werror den Build bräche.
	target_compile_options (AddOn PUBLIC -Wall -Werror -fvisibility=hidden
		-Wno-multichar -Wno-ctor-dtor-privacy -Wno-invalid-offsetof -Wno-ignored-qualifiers
		-Wno-reorder -Wno-overloaded-virtual -Wno-unused-parameter -Wno-missing-field-initializers
		-Wno-unknown-pragmas -Wno-missing-braces -Wno-unused-private-field -Wno-return-std-move
		-Wno-unused-value -Wno-switch -Wno-deprecated -Wno-shorten-64-to-32)
endif ()

add_dependencies (AddOn AddOnResources)

get_filename_component (APIDevKitModulesDir "${AC_API_DEVKIT_DIR}/Support/Modules" ABSOLUTE)
file (GLOB GSIncludeFolders ${APIDevKitModulesDir}/*)
foreach (includeFolder ${GSIncludeFolders})
	target_include_directories (AddOn PUBLIC "${includeFolder}")
endforeach ()

if (WIN32)
	# Unter Windows liegen die Importbibliotheken je Modul in `Modules/<Modul>/Win`.
	file (GLOB GSLinkLibs ${APIDevKitModulesDir}/*/Win/*.lib)
	foreach (linkLib ${GSLinkLibs})
		target_link_libraries (AddOn ${linkLib})
	endforeach ()
else ()
	get_filename_component (APIDevKitLinkLibDir "${AC_API_DEVKIT_DIR}/Support/Frameworks" ABSOLUTE)
	# Nur Frameworks und dylibs verlinken: Finder legt dort gelegentlich eine
	# .DS_Store ab, die ld als unbekannten Dateityp ablehnt.
	file (GLOB GSLinkLibFolders ${APIDevKitLinkLibDir}/*.framework ${APIDevKitLinkLibDir}/*.dylib)
	foreach (linkLibFolder ${GSLinkLibFolders})
		target_link_libraries (AddOn ${linkLibFolder})
	endforeach ()
endif ()
