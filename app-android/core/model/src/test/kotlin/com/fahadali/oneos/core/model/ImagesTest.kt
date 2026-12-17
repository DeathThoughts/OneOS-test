package com.fahadali.oneos.core.model

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ImagesTest {
    private val n6 = Images.FIND_N6
    private val pixel = Images.PIXEL_YOGI
    private val xin = Images.FIND_X9U_IN_1105

    /** A sample of an image an earlier build took (none is retired in 0.4.11). */
    private val old = RetiredImage(
        id = "coloros16-findx8u",
        shortName = "Find X8 Ultra",
        gzName = "OneOS_ColorOS16_FindX8Ultra.img.gz",
        gzBytes = 4_000_000_001L,
        rawBytes = 9_000_000_000L,
    )

    @Test
    fun rawImageHeaderDistinguishesFilesystemsFromContainers() {
        val header = ByteArray(Images.RAW_HEADER_BYTES)
        val fields = java.nio.ByteBuffer.wrap(header).order(java.nio.ByteOrder.LITTLE_ENDIAN)
        assertNull(Images.rawFilesystem(header))
        fields.putShort(1080, 0xef53.toShort())
        assertEquals("ext4", Images.rawFilesystem(header))
        fields.putInt(1024, 0xe0f5e1e2.toInt())
        assertNull(Images.rawFilesystem(header))
        fields.putShort(1080, 0)
        assertEquals("erofs", Images.rawFilesystem(header))
        assertNull(Images.rawFilesystem(header.copyOf(1081)))
        fields.putInt(0, 0xed26ff3a.toInt())
        assertNull(Images.rawFilesystem(header))
    }

    @Test
    fun rebuiltOnePlus16ArchiveIsRecognizedOnBaseGalaxyS23() {
        val image = Images.COLOROS17_PYB110
        val archive = ImageFileCheck(
            "pyb110-system-img-untested.zip", 7_508_245_938L,
            "14eafb346a6a97ad94fc840d5e319af87aace20956f30eeb40aaa3aac9306c59", 7_508_245_938L,
        )
        assertEquals(ImageState.VERIFIED, ImageIdentifier.identify(archive, Profiles.S_8550).state)
        assertEquals(ImageState.WRONG_FOR_PHONE, ImageIdentifier.identify(archive, Profiles.S_PLUS_8550).state)
        assertEquals("system.img", image.zipEntryName)
        assertTrue(image.rawMatches(13_810_913_280L, "1b7057a78c6a0f834e5020832c3ef2f82cafba5570d62559e9cb2d6761d86f4c"))
        assertEquals(ImageState.UNKNOWN, ImageIdentifier.identify(
            ImageFileCheck("OneOS_ColorOS17_OnePlus16.img.gz", 1_880_903_860L), Profiles.S_8550,
        ).state)
    }

    @Test
    fun rebuiltOnePlus16GzipUsesTheSameRawPinAndChecksItsOwnArchive() {
        val archive = ImageFileCheck(
            "OneOS_ColorOS17_OnePlus16.img.gz", 7_437_913_442L,
            "11b89e48e57a924fbd3c91f6b3839913514a50273da87cf88f86201532010569", 7_437_913_442L,
        )
        val detected = ImageIdentifier.identify(archive, Profiles.S_8550)
        assertEquals(ImageState.VERIFIED, detected.state)
        assertEquals(Images.ID_COLOROS17_PYB110, detected.image?.id)
        assertEquals(null, detected.image?.zipEntryName)
        assertEquals(Images.COLOROS17_PYB110.rawSha256, detected.image?.rawSha256)
        assertEquals(Images.COLOROS17_PYB110.rawBytes, detected.image?.rawBytes)
        val facts = Fixtures.facts(
            model = "SM-S911B", device = Profiles.S_8550.codename,
            soc = SocProps(manufacturer = "QTI", model = Profiles.S_8550.socModel),
        )
        val report = SwitchGates.evaluate(GatePhase.PREPARE, GateInput(
            facts = facts, screenLockSet = false, oldSwitcherInstalled = false,
            installd = null, stage = null, imageFile = archive,
        ))
        assertEquals(detected.image, report.image)
        assertEquals(PackageSets.ID_PYB110_S23, report.set?.id)
        assertEquals(ImageState.DAMAGED, ImageIdentifier.identify(
            archive.copy(sha256 = "0".repeat(64)), Profiles.S_8550,
        ).state)
        assertEquals(ImageState.UNKNOWN, ImageIdentifier.identify(
            ImageFileCheck("pyb110-guest-donor-complete-untested.zip", 7_437_913_732L), Profiles.S_8550,
        ).state)
        assertEquals(ImageState.WRONG_FOR_PHONE, ImageIdentifier.identify(archive, Profiles.S_PLUS_8550).state)
    }

    @Test
    fun popsicleImportTakesTheInnerZipOnGalaxyS23() {
        val popsicle = Images.HYPEROS_POPSICLE
        val inner = ImageFileCheck(popsicle.gzName, popsicle.gzBytes, popsicle.gzSha256, popsicle.gzBytes)
        val s23 = Profiles.S_8550
        assertEquals("system.img", popsicle.zipEntryName)
        assertEquals(popsicle.downloadUrl, popsicle.mirrorUrl)
        assertEquals(ImageState.VERIFIED, ImageIdentifier.identify(inner, s23).state)
        assertEquals(ImageState.WRONG_FOR_PHONE, ImageIdentifier.identify(inner, Profiles.S_PLUS_8550).state)
        assertEquals(ImageState.UNKNOWN, ImageIdentifier.identify(ImageFileCheck("HyperOS.4.17.Pro.Max.zip", 3_999_449_347L), s23).state)
        assertEquals(ImageState.UNKNOWN, ImageIdentifier.identify(ImageFileCheck("HyperOS.4.17.Pro.Max.zip.001", 1_999_724_809L), s23).state)
        val raw = ImageIdentifier.identify(ImageFileCheck("system.img", popsicle.rawBytes), s23)
        assertEquals(ImageState.UNCOMPRESSED, raw.state)
        assertTrue(raw.finding.detail.contains(popsicle.gzName))
        assertTrue(popsicle.presentsGms)
        assertFalse(popsicle.gmsHideable)
        assertNull(popsicle.testedOn)
    }

    @Test
    fun madridImportTakesTheInnerZipOnGalaxyS23() {
        val madrid = Images.HYPEROS_MADRID
        val inner = ImageFileCheck(madrid.gzName, madrid.gzBytes, madrid.gzSha256, madrid.gzBytes)
        assertEquals("system.img", madrid.zipEntryName)
        assertEquals(ImageState.VERIFIED, ImageIdentifier.identify(inner, Profiles.S_8550).state)
        assertEquals(ImageState.WRONG_FOR_PHONE, ImageIdentifier.identify(inner, Profiles.S_PLUS_8550).state)
        assertEquals(ImageState.UNCOMPRESSED, ImageIdentifier.identify(ImageFileCheck("system.img", madrid.rawBytes), Profiles.S_8550).state)
        assertTrue(madrid.presentsGms)
        assertFalse(madrid.gmsHideable)
        assertNull(madrid.testedOn)
    }

    @Test
    fun twinityImportTakesTheInnerZipOnGalaxyS23() {
        val twinity = Images.COLOROS17_TWINTY4C
        val inner = ImageFileCheck(twinity.gzName, twinity.gzBytes, twinity.gzSha256, twinity.gzBytes)
        val s23 = Profiles.S_8550
        assertEquals("system.img", twinity.zipEntryName)
        assertEquals(twinity.downloadUrl, twinity.mirrorUrl)
        assertEquals(5_186_666_434L, twinity.gzBytes)
        assertEquals("71ad5919cbb6d813b8815e6dc4b27790c23724ca4f7441eb2a5c1ace08fbdc4e", twinity.gzSha256)
        assertEquals(10_238_496_768L, twinity.rawBytes)
        assertEquals("3d918b88d7ab4cf8f49854414d872f8c959d13d0a62e3f2691a5f5c9c0a57189", twinity.rawSha256)
        assertEquals(ImageState.VERIFIED, ImageIdentifier.identify(inner, s23).state)
        assertEquals(ImageState.WRONG_FOR_PHONE, ImageIdentifier.identify(inner, Profiles.S_PLUS_8550).state)
        assertEquals(ImageState.UNKNOWN, ImageIdentifier.identify(ImageFileCheck("OneOS_ColorOS17_Twinity4c.zip.001", 1_900_000_000L), s23).state)
        val raw = ImageIdentifier.identify(ImageFileCheck("system.img", twinity.rawBytes), s23)
        assertEquals(ImageState.UNCOMPRESSED, raw.state)
        assertTrue(raw.finding.detail.contains(twinity.gzName))
        assertFalse(twinity.googleServices)
        assertFalse(twinity.presentsGms)
        assertFalse(twinity.gmsHideable)
        assertNull(twinity.testedOn)
    }

    /** LineageOS 24 built for the Galaxy S23 itself (dm1q), a GitHub pre-release, offered on the base S23 only. */
    @Test
    fun lineageS23BuildIsTheBaseGalaxyS23s() {
        val image = Images.LINEAGE24_DM1Q
        assertEquals("lineage24-dm1q", image.id)
        // switcher/assets/boot_status.sh names the boot splash "LineageOS 24" from ids that start with "lineage".
        assertTrue(Images.ID_LINEAGE24_DM1Q.startsWith("lineage"))
        assertEquals(SystemFamily.LINEAGE, image.family)
        assertEquals("LineageOS 24, Galaxy S23 build", image.label)
        assertEquals("Galaxy S23", image.shortName)
        assertEquals("LineageOS 24", image.name)
        assertEquals("Galaxy S23 build", image.variant)
        assertEquals("LineageOS 24 · Galaxy S23 build (Android 17)", image.displayName)
        assertEquals("LineageOS 24 (Android 17) built for the Galaxy S23 itself. Experimental, untested. Google apps come from One UI.", image.blurb)
        assertEquals("https://github.com/DeathThoughts/OneOS-test/releases/tag/lineage24-dm1q-nightly-20261210", image.downloadUrl)
        assertEquals("https://github.com/DeathThoughts/OneOS-test/releases/download/lineage24-dm1q-nightly-20261210/OneOS_LineageOS24_S23.img.gz", image.mirrorUrl)
        assertEquals(37, image.sdk)
        assertEquals("CP2A.260605.016", image.buildId)
        assertEquals("OneOS_LineageOS24_S23.img.gz", image.gzName)
        assertEquals(1_019_704_936L, image.gzBytes)
        assertEquals("3715118bd66bef021b5f1db505bd541a4457dd978640e1adcdce09d9621f28bf", image.gzSha256)
        assertEquals(2_247_540_736L, image.rawBytes)
        assertEquals("7833f28f493d455e8694e0f8028bf4d400e9cc04345165cb0112d7a9db27da45", image.rawSha256)
        assertNull(image.zipEntryName)
        assertNull(image.testedOn)
        assertEquals(emptyList<String>(), image.cpuRequired)
        assertEquals(emptyList<String>(), image.cpuUsedByApps)
        // Google apps as for the OnePlus 15 build: One UI's, through guest_google.sh; a launch may hide them.
        assertEquals(Images.LINEAGE24.googleServices, image.googleServices)
        assertEquals(Images.LINEAGE24.presentsGms, image.presentsGms)
        assertEquals(Images.LINEAGE24.gmsHideable, image.gmsHideable)
        assertTrue(image.gmsHideable)
        // Its overlays are the base S23's: no other phone offers it.
        assertEquals(listOf(Profiles.S_8550), Profiles.BUILT_IN.filter { it.choice(image.id) != null })
        assertEquals(listOf(Profiles.ID_S_8550), Profiles.RELEASE.filter { it.choice(image.id) != null }.map { it.id })
        val archive = ImageFileCheck(image.gzName, image.gzBytes, image.gzSha256, image.gzBytes)
        assertEquals(ImageState.VERIFIED, ImageIdentifier.identify(archive, Profiles.S_8550).state)
        for (p in listOf(Profiles.S_PLUS_8550, Profiles.S_ULTRA_8550, Profiles.S_8550_JP, Profiles.S_ULTRA_8550_JP)) {
            assertEquals(p.id, ImageState.WRONG_FOR_PHONE, ImageIdentifier.identify(archive, p).state)
        }
        assertEquals(ImageState.UNCOMPRESSED, ImageIdentifier.identify(ImageFileCheck("system.raw", image.rawBytes), Profiles.S_8550).state)
        // On the S23 both LineageOS builds are offered, told apart by the variant.
        assertEquals("LineageOS 24 · Galaxy S23 build", Images.systemName(image, Profiles.S_8550))
    }

    @Test
    fun builtInTable() {

        assertEquals("coloros17-findn6", n6.id)
        assertEquals("OneOS_ColorOS17_FindN6_Global.img.gz", n6.gzName)
        // 0.4.38: the global build (CPH2765 EX01, no debloat), 2026-11-01.
        assertEquals(7_213_271_568L, n6.gzBytes)
        assertEquals("b3061160ab3fdb37cd491e94c05e41238898320c1a5efb016debabc20991f3ee", n6.gzSha256)
        assertEquals(Images.SHARED_FOLDER_URL, n6.downloadUrl)
        assertEquals(14_829_686_784L, n6.rawBytes)
        assertEquals("eec6c10581657b17f3164d6f964c749b351c4a7ec07233840da5f6a0ce28a47c", n6.rawSha256)
        // The typical size the space hints quote stays the CN build's; a chosen image uses its own.
        assertTrue(n6.rawBytes > SpaceRule.TYPICAL_IMAGE_BYTES)

        // 0.3.7: the Pixel 11 Fold image, verified on the server (gunzip of the .gz == image, 2026-10-24).
        assertEquals("pixel11fold-yogi", pixel.id)
        assertEquals("OneOS_Pixel11Fold_Full_ZFold8.img.gz", pixel.gzName)
        assertEquals(3_288_346_862L, pixel.gzBytes)
        assertEquals("8fbe950c47629c439af0807fc6bbb2afa29308c65c215849bcfa7a01f6b9290d", pixel.gzSha256)
        assertEquals(6_559_223_808L, pixel.rawBytes)
        assertEquals("8b303c37916288545b3b4a317c368d89680b5c3ce09873dc764381ddd0e32830", pixel.rawSha256)
        assertEquals("CD1A.261005.003.B1", pixel.buildId)
        assertEquals("Pixel 11 Fold", pixel.name)
        assertEquals(null, pixel.variant)
        assertEquals("Z Fold (F8U)", pixel.testedOn)
        assertEquals(6_559_223_808L - (1L shl 32), pixel.gzIsize)
        // Its loader is built for SVE2 (the disassembly of its linker64); SME and MOPS have fallbacks.
        assertEquals(listOf("sve", "sve2"), pixel.cpuRequired)
        assertEquals(emptyList<String>(), pixel.cpuUsedByApps)
        // The Pixel images and Infinity-X (0.4.27) have Google services and their sessions present them; the
        // Find X9 Ultra IN build, Nothing OS (0.4.33) and the Find N6 global build (0.4.38) have them in the
        // image and a launch may hide them
        // (Nothing's are product/priv-app GmsCore, Phonesky, GooglePartnerSetup, GoogleRestore, ConfigUpdater
        // and system_ext/priv-app GoogleServicesFramework: six folders guest_prepare.sh's patterns cover).
        assertEquals(
            listOf(n6, xin, pixel, Images.PIXEL_KODIAK, Images.PIXEL_KOMODO, Images.INFINITYX, Images.HYPEROS_HONGKONG, Images.HYPEROS_POPSICLE, Images.HYPEROS_MADRID, Images.NOTHING_METROID, Images.NOTHING_ASTEROIDS, Images.OXYGEN16, Images.OXYGEN17_PAD, Images.ORIGINOS7, Images.LINEAGE24, Images.LINEAGE24_DM1Q, Images.ONEUI95, Images.PIXELOS_ONYX, Images.EVOX_GARNET, Images.EVOX_TREBLE, Images.ANDROID18_GSI, Images.PIXEL18_PANTHER),
            Images.ALL.filter { it.googleServices },
        )
        // 0.5.06: LineageOS 24 has none of its own: its Google apps are One UI's, laid over the guest at session time
        // (guest_google.sh, set "lineage"), as for the ColorOS images, so a launch may hide them (root's IMAGES_GMS)
        // and none is presented from a payload.
        assertTrue(Images.LINEAGE24.googleServices)
        assertFalse(Images.LINEAGE24.presentsGms)
        assertTrue(Images.LINEAGE24.gmsHideable)
        // switcher/assets/boot_status.sh names the boot splash "LineageOS 24" from image ids that start with "lineage".
        assertTrue(Images.ID_LINEAGE.startsWith("lineage"))
        assertEquals(SystemFamily.LINEAGE, Images.LINEAGE24.family)
        assertEquals("LineageOS 24", Images.LINEAGE24.name)
        assertEquals("OnePlus 15", Images.LINEAGE24.shortName)
        // 0.5.22: One UI 9.5 (Galaxy S26 Ultra build): its own family, Google services from its gmssystem payload, on the shared folder
        // and the mirror; boot_status.sh names the splash from ids that start with "oneui".
        val oneui = Images.ONEUI95
        assertEquals("oneui95-s948b", oneui.id)
        assertTrue(Images.ID_ONEUI95.startsWith("oneui"))
        assertEquals("One UI 9.5, Galaxy S26 Ultra build", oneui.label)
        assertEquals("Galaxy S26 Ultra", oneui.shortName)
        assertEquals("One UI 9.5", oneui.name)
        assertEquals("One UI 9.5 (Android 17)", oneui.displayName)
        assertEquals(37, oneui.sdk)
        assertEquals("OneOS_OneUI9.5b2_S26Ultra.img.gz", oneui.gzName)
        assertEquals(7_922_328_828L, oneui.gzBytes)
        assertEquals("5685da06cd728a086d6c9e663d06bc7e567d8a5d6b9410b08f556610773f46bb", oneui.gzSha256)
        assertEquals(14_280_736_768L, oneui.rawBytes)
        assertEquals("b3056a4613afe4584bb1f9ee40561a98f70e0898ceeafec2b4d156c0a59f6523", oneui.rawSha256)
        assertEquals(Images.SHARED_FOLDER_URL, oneui.downloadUrl)
        assertEquals("https://sourceforge.net/projects/oneos-mirror/files/images/OneOS_OneUI9.5b2_S26Ultra.img.gz/download", oneui.mirrorUrl)
        assertEquals(null, oneui.testedOn)
        assertTrue(oneui.googleServices)
        assertTrue(oneui.presentsGms)
        assertFalse(oneui.gmsHideable)
        assertEquals(SystemFamily.ONEUI, oneui.family)
        // 0.4.73: OriginOS 7 presents the Play services of its own gmssystem payload, as the Pixel images.
        assertEquals(listOf(pixel, Images.PIXEL_KODIAK, Images.PIXEL_KOMODO, Images.INFINITYX, Images.HYPEROS_HONGKONG, Images.HYPEROS_POPSICLE, Images.HYPEROS_MADRID, Images.NOTHING_ASTEROIDS, Images.ORIGINOS7, Images.ONEUI95, Images.PIXELOS_ONYX, Images.EVOX_GARNET, Images.PIXEL18_PANTHER), Images.ALL.filter { it.presentsGms })
        assertEquals(listOf(n6, xin, Images.NOTHING_METROID, Images.OXYGEN16, Images.OXYGEN17_PAD, Images.LINEAGE24, Images.LINEAGE24_DM1Q, Images.EVOX_TREBLE, Images.ANDROID18_GSI), Images.ALL.filter { it.gmsHideable })
        assertTrue(pixel.copy(presentsGms = false).gmsHideable)
        assertEquals(
            listOf(n6, xin, Images.COLOROS17_TWINTY4C, Images.COLOROS17_PYB110, pixel, Images.PIXEL_KODIAK, Images.PIXEL_KOMODO, Images.INFINITYX, Images.HYPEROS_LHASA, Images.HYPEROS_HONGKONG, Images.HYPEROS_POPSICLE, Images.HYPEROS_MADRID, Images.NOTHING_METROID, Images.NOTHING_ASTEROIDS, Images.OXYGEN16,
                Images.OXYGEN17_PAD, Images.ORIGINOS7, Images.LINEAGE24, Images.LINEAGE24_DM1Q, Images.ONEUI95, Images.PIXELOS_ONYX, Images.EVOX_GARNET, Images.EVOX_TREBLE, Images.ANDROID18_GSI, Images.PIXEL18_PANTHER),
            Images.ALL,
        )
        // 0.4.67: OxygenOS 16 is the one SDK 36 image, of its own family; nothing past ARMv8.2 in its core binaries.
        assertEquals(listOf(Images.OXYGEN16), Images.ALL.filter { it.sdk == 36 })
        assertEquals(SystemFamily.OXYGENOS, Images.OXYGEN16.family)
        assertEquals(emptyList<String>(), Images.OXYGEN16.cpuRequired)
        // HyperOS (docs/hyperos.md): on the shared folder from 0.4.31; its own system family.
        val hyper = Images.HYPEROS_LHASA
        assertEquals("hyperos-lhasa", hyper.id)
        assertEquals("OneOS_HyperOS_Xiaomi18Fold_ZFold8.img.gz", hyper.gzName)
        assertEquals(4_666_011_150L, hyper.gzBytes)
        assertEquals("745e43c2d116c4277af06b65c5d8fbaefec11731dcc23f0c067631fce04554a3", hyper.gzSha256)
        assertEquals(7_749_939_200L, hyper.rawBytes)
        assertEquals("269309b8869d4de41c5c852d230b4b7075b8ff733d9244f4fb868ec7109baeac", hyper.rawSha256)
        assertEquals(Images.SHARED_FOLDER_URL, hyper.downloadUrl)
        assertEquals(null, hyper.testedOn)
        assertEquals(SystemFamily.HYPEROS, hyper.family)
        assertEquals("HyperOS (Android 17)", hyper.displayName)
        // HyperOS 4 Global (0.5.27): Xiaomi's global build, with Google apps (GmsCore presented from its gmssystem payload).
        val hk = Images.HYPEROS_HONGKONG
        assertEquals("hyperos-hongkong", hk.id)
        assertEquals("HyperOS 4 Global", hk.label)
        assertEquals("HyperOS 4", hk.name)
        assertEquals("OneOS_HyperOS4_Global.img.gz", hk.gzName)
        assertEquals(5_626_496_228L, hk.gzBytes)
        assertEquals("c9dbf413b8d4cd14387b2cac68b6d5a62a160c920f7b63dc55f07216828258b7", hk.gzSha256)
        assertEquals(10_482_176_000L, hk.rawBytes)
        assertEquals("29083fa42c8144637066015d9648f9c927ddf761eefdf78989024e88f13e1721", hk.rawSha256)
        assertEquals("CP2A.260605.016", hk.buildId)
        assertEquals(37, hk.sdk)
        assertEquals(Images.SHARED_FOLDER_URL, hk.downloadUrl)
        assertEquals("Galaxy A36", hk.testedOn)
        assertEquals(SystemFamily.HYPEROS, hk.family)
        assertTrue(hk.googleServices && hk.presentsGms && !hk.gmsHideable)
        // Nothing OS 5.0 (docs/nothing.md): built here from the Metroid (A024) firmware with MysticGSI,
        // its own system family, untested on a phone. Its loader uses SVE/SVE2, as the Pixel 11 builds do.
        val nothing = Images.NOTHING_METROID
        assertEquals("nothingos5-metroid", nothing.id)
        assertEquals("OneOS_NothingOS5_Metroid.img.gz", nothing.gzName)
        assertEquals(3_276_156_748L, nothing.gzBytes)
        assertEquals("3026923ea476e998fd1ae828f441937106ffbe8fbaf613a316bce444998997bd", nothing.gzSha256)
        assertEquals(6_067_867_648L, nothing.rawBytes)
        assertEquals("484f0e3a3dd2929f37b3201a57ceaf56aeca98b049a6a1f58558a2139f8a0b7b", nothing.rawSha256)
        assertEquals("AQ3A.250924.001", nothing.buildId)
        assertEquals(Images.SHARED_FOLDER_URL, nothing.downloadUrl)
        assertEquals("Galaxy Z Fold8 Ultra", nothing.testedOn) // 0.5.15: the owner's runs
        assertEquals(emptyList<String>(), nothing.cpuRequired) // 0.4.36: no SVE needed after all
        assertEquals(emptyList<String>(), nothing.cpuUsedByApps)
        assertEquals(SystemFamily.NOTHING, nothing.family)
        assertEquals("Nothing OS 5.0 (Android 17)", nothing.displayName)
        assertEquals(6_067_867_648L - (1L shl 32), nothing.gzIsize)
        // 0.4.11: the Find X9 Ultra IN build is back (0.3.3-0.3.6, dropped in 0.3.7); 0.5.10: the November build is the only one.
        assertEquals("coloros17-findx9u-in-1105", xin.id)
        assertEquals("OneOS_ColorOS17_FindX9Ultra_IN_1105.img.gz", xin.gzName)
        assertEquals(7_102_560_387L, xin.gzBytes)
        assertEquals("43eeb00bcb7105c406d5fe299259fb8e84568c6631e6c8d763bb3ff23b1d0d20", xin.gzSha256)
        assertEquals(14_782_214_144L, xin.rawBytes)
        assertEquals("6c089f2d043d60f34b40dd58ad44f88621163163c1664121753311a115da8d7c", xin.rawSha256)
        assertEquals(null, xin.testedOn)
        assertEquals(xin, Images.byGzSize(7_102_560_387L))
        assertEquals(xin, Images.byRawSize(14_782_214_144L))
        assertEquals("Find X9 Ultra IN (Nov)", Images.shortName(xin.id))
        // 0.5.10: the first Find X9 Ultra IN build is retired: still known by name, no longer a table image,
        // and its stage's data may be kept for the November build (and for nothing else, never back).
        assertNull(Images.byId(Images.ID_FIND_X9U_IN))
        assertNull(Images.byGzSize(7_071_596_999L))
        assertNull(Images.byRawSize(14_669_168_640L))
        assertEquals("Find X9 Ultra IN", Images.shortName(Images.ID_FIND_X9U_IN))
        assertEquals(mapOf(Images.ID_FIND_X9U_IN to Images.ID_FIND_X9U_IN_1105), Images.DATA_UPGRADES)
        // 0.4.51: the debloated Find X9 Ultra build is retired; a retired image's name stays known (old stages,
        // the last session), and its file is named, not called "not a OneOS image".
        assertEquals(listOf("coloros17-findx9u", "coloros17-findx9u-in"), Images.RETIRED.map { it.id })
        assertEquals(ImageIdentifier.R_RETIRED, ImageIdentifier.identify(ImageFileCheck("OneOS_ColorOS17_FindX9Ultra_S26U.img.gz", 5_290_346_735L), Profiles.S_ULTRA_8850).finding.reason)
        assertEquals("Find X8 Ultra", Images.shortName(old.id, retired = listOf(old)))
        assertEquals("Find N6", Images.shortName(n6.id))
        assertEquals("not-an-image", Images.shortName("not-an-image"))
        // Guest data stays with its own system (0.3.7): the ColorOS builds and the Pixel images.
        assertEquals(
            listOf(
                SystemFamily.COLOROS, SystemFamily.COLOROS, SystemFamily.COLOROS, SystemFamily.COLOROS,
                SystemFamily.PIXEL, SystemFamily.PIXEL, SystemFamily.PIXEL,
                SystemFamily.INFINITYX, SystemFamily.HYPEROS, SystemFamily.HYPEROS, SystemFamily.HYPEROS, SystemFamily.HYPEROS, SystemFamily.NOTHING, SystemFamily.NOTHING, SystemFamily.OXYGENOS, SystemFamily.OXYGENOS, SystemFamily.ORIGINOS, SystemFamily.LINEAGE, SystemFamily.LINEAGE, SystemFamily.ONEUI, SystemFamily.PIXELOS, // 0.5.35: PixelOS its own family
                SystemFamily.PIXEL, // 0.5.56: Evolution X in the Pixel family for the A36 test
                SystemFamily.PIXEL, // EvoX Treble trial, base S23
                SystemFamily.PIXEL, // Android 18 Developer Preview (Google's GSI) in the Pixel family for its data
                SystemFamily.PIXEL, // Android 18 Developer Preview, Pixel 7 build
            ),
            Images.ALL.map { it.family },
        )
        // The Pixel 9 Pro XL image (0.4.22) needs no SVE, unlike the Pixel 11 builds.
        assertEquals(emptyList<String>(), Images.PIXEL_KOMODO.cpuRequired)
        assertEquals(listOf("sve", "sve2"), Images.PIXEL_KODIAK.cpuRequired)
        for (i in Images.ALL) assertEquals(i.id, i.id.startsWith("coloros17-"), i.family == SystemFamily.COLOROS)

        for (i in Images.ALL) {
            // 0.4.67: SDK 37 (One UI 9) for all but OxygenOS 16 (SDK 36, One UI 8); 0.5.41 OxygenOS 17 for tablets is SDK 37.
            assertEquals(i.id, if (i.id == Images.ID_OXYGEN16) 36 else 37, i.sdk)
            for (h in listOf(i.gzSha256, i.rawSha256)) assertTrue(h.matches(Regex("[0-9a-f]{64}")))
        }
        // Sizes tell the images apart (the picker identifies by size first).
        val sizes = Images.ALL.flatMap { listOf(it.gzBytes, it.rawBytes) }
        assertEquals(sizes.size, sizes.toSet().size)
        assertEquals(xin, Images.byGzSize(xin.gzBytes))
        assertEquals(n6, Images.byRawSize(14_829_686_784L))
        assertNull(Images.byGzSize(5_290_346_734L))
        assertTrue(xin.rawMatches(xin.rawBytes, xin.rawSha256.uppercase()))
        assertTrue(!xin.rawMatches(xin.rawBytes - 1, xin.rawSha256))
    }

    private fun id(check: ImageFileCheck, profile: PhoneProfile? = Profiles.S_ULTRA_8850) = ImageIdentifier.identify(check, profile)

    @Test
    fun verifiedOnlyWithTheRightSizeAndHash() {
        val ok = id(ImageFileCheck(xin.gzName, xin.gzBytes, xin.gzSha256, xin.gzBytes))
        assertEquals(ImageState.VERIFIED, ok.state)
        assertEquals(Level.OK, ok.finding.level)
        assertEquals(xin, ok.image)

        val n6OnFold = ImageIdentifier.identify(ImageFileCheck(null, n6.gzBytes, n6.gzSha256, n6.gzBytes), Profiles.F8U)
        assertEquals(ImageState.VERIFIED, n6OnFold.state)
    }

    @Test
    fun sizeOnlyIsNotEnough() {
        val r = id(ImageFileCheck(xin.gzName, xin.gzBytes))
        assertEquals(ImageState.NOT_CHECKED, r.state)
        assertEquals(Level.BLOCK, r.finding.level)
        assertEquals("Check the file first", r.finding.title)
    }

    @Test
    fun wrongHashOrTruncatedIsDamaged() {
        val badHash = id(ImageFileCheck("x.img.gz", xin.gzBytes, "0".repeat(64), xin.gzBytes))
        assertEquals(ImageState.DAMAGED, badHash.state)
        assertEquals(Level.BLOCK, badHash.finding.level)
        assertTrue(badHash.finding.detail.contains("Download it again"))

        // The provider said the right size, but the stream ended early.
        val short = id(ImageFileCheck("x.img.gz", xin.gzBytes, xin.gzSha256, xin.gzBytes - 1))
        assertEquals(Level.BLOCK, short.finding.level)

        // Hash right, provider size different: refused.
        val mixed = id(ImageFileCheck("x.img.gz", xin.gzBytes + 1, xin.gzSha256, xin.gzBytes))
        assertEquals(ImageState.DAMAGED, mixed.state)
    }

    @Test
    fun wrongImageForThePhone() {
        val n6OnS26 = id(ImageFileCheck("OneOS_ColorOS17_FindN6_Global.img.gz", n6.gzBytes, n6.gzSha256, n6.gzBytes))
        assertEquals(ImageState.WRONG_FOR_PHONE, n6OnS26.state)
        assertEquals(Level.BLOCK, n6OnS26.finding.level)
        // The BLOCK names every image the phone takes.
        assertEquals(
            "This is the Find N6 image; Galaxy S26 Ultra takes the Find X9 Ultra IN (Nov) image (OneOS_ColorOS17_FindX9Ultra_IN_1105.img.gz) " +
                "or the Pixel 11 Pro image (OneOS_Pixel11Pro_Full_S26U.img.gz) " +
                "or the Infinity-X image (OneOS_InfinityX_FindX9Ultra.img.gz) or the OnePlus 15 image (OneOS_LineageOS24_OnePlus15.img.gz) or the Xiaomi 18 Fold image (OneOS_HyperOS_Xiaomi18Fold_ZFold8.img.gz) " +
                "or the HyperOS 4 Global image (OneOS_HyperOS4_Global.img.gz) or the Nothing OS image (OneOS_NothingOS5_Metroid.img.gz) or the OriginOS 7 image (OneOS_OriginOS7_PD2609MA.img.gz) or the PixelOS image (OneOS_PixelOS17_POCOF7.img.gz) or the Evolution X image (OneOS_EvolutionX17_RedmiNote13Pro.img.gz) or the Pixel 18 image (OneOS_Pixel7_Android18_DP21.img.gz) or the Galaxy S26 Ultra image (OneOS_OneUI9.5b2_S26Ultra.img.gz).",
            n6OnS26.finding.detail,
        )
        // The Pixel image is the Fold's only (0.3.7): refused on an S Ultra and the Galaxy S25, by size alone already.
        for (p in listOf(Profiles.S_ULTRA_8850, Profiles.S_ULTRA_8750, Profiles.S_8750)) {
            for (check in listOf(ImageFileCheck(null, pixel.gzBytes, pixel.gzSha256, pixel.gzBytes), ImageFileCheck(null, pixel.gzBytes))) {
                val pixelOnBar = ImageIdentifier.identify(check, p)
                assertEquals(p.id, ImageState.WRONG_FOR_PHONE, pixelOnBar.state)
                assertEquals(pixel, pixelOnBar.image)
                assertTrue(pixelOnBar.finding.detail, pixelOnBar.finding.detail.startsWith("This is the Pixel 11 Fold image; ${p.label} takes the Find X9 Ultra IN (Nov) image"))
            }
        }
        // The Galaxy Z Fold7 takes the Find N6 image, Infinity-X (0.4.27) and HyperOS (0.4.31), no Pixel: Pixel 11's system code needs
        // SVE, which SM8750 lacks.
        val pixelOnFold7 = ImageIdentifier.identify(ImageFileCheck(null, pixel.gzBytes, pixel.gzSha256, pixel.gzBytes), Profiles.FOLD7)
        assertEquals(ImageState.WRONG_FOR_PHONE, pixelOnFold7.state)
        assertEquals(
            "This is the Pixel 11 Fold image; Galaxy Z Fold7 takes the Find N6 image (OneOS_ColorOS17_FindN6_Global.img.gz) " +
                "or the Infinity-X image (OneOS_InfinityX_FindX9Ultra.img.gz) or the OnePlus 15 image (OneOS_LineageOS24_OnePlus15.img.gz) or the Xiaomi 18 Fold image (OneOS_HyperOS_Xiaomi18Fold_ZFold8.img.gz) " +
                "or the HyperOS 4 Global image (OneOS_HyperOS4_Global.img.gz) or the Nothing OS image (OneOS_NothingOS5_Metroid.img.gz) or the OriginOS 7 image (OneOS_OriginOS7_PD2609MA.img.gz) or the Evolution X image (OneOS_EvolutionX17_RedmiNote13Pro.img.gz) or the Galaxy S26 Ultra image (OneOS_OneUI9.5b2_S26Ultra.img.gz).",
            pixelOnFold7.finding.detail,
        )
        // The owner does not want the X9U (CN) image on his Fold; by size alone already.
        for (check in listOf(ImageFileCheck(null, xin.gzBytes, xin.gzSha256, xin.gzBytes), ImageFileCheck(null, xin.gzBytes))) {
            val x9uOnFold = ImageIdentifier.identify(check, Profiles.F8U)
            assertEquals(ImageState.WRONG_FOR_PHONE, x9uOnFold.state)
            assertEquals(Level.BLOCK, x9uOnFold.finding.level)
            assertEquals(xin, x9uOnFold.image)
            assertEquals(
                "This is the Find X9 Ultra IN (Nov) image; Z Fold (F8U) takes the Find N6 image (OneOS_ColorOS17_FindN6_Global.img.gz) " +
                    "or the Pixel 11 Fold image (OneOS_Pixel11Fold_Full_ZFold8.img.gz) or the Infinity-X image (OneOS_InfinityX_FindX9Ultra.img.gz) " +
                    "or the OnePlus 15 image (OneOS_LineageOS24_OnePlus15.img.gz) or the Xiaomi 18 Fold image (OneOS_HyperOS_Xiaomi18Fold_ZFold8.img.gz) " +
                    "or the HyperOS 4 Global image (OneOS_HyperOS4_Global.img.gz) or the Nothing OS image (OneOS_NothingOS5_Metroid.img.gz) or the OriginOS 7 image (OneOS_OriginOS7_PD2609MA.img.gz) or the Evolution X image (OneOS_EvolutionX17_RedmiNote13Pro.img.gz) or the Galaxy S26 Ultra image (OneOS_OneUI9.5b2_S26Ultra.img.gz).",
                x9uOnFold.finding.detail,
            )
        }
        // The unpacked image of one the phone does not take: what it takes, not that image's .gz.
        val rawN6OnS25 = ImageIdentifier.identify(ImageFileCheck("n6.img", n6.rawBytes), Profiles.S_ULTRA_8750)
        assertEquals(ImageState.UNCOMPRESSED, rawN6OnS25.state)
        assertTrue(rawN6OnS25.finding.detail.contains("Galaxy S25 Ultra takes"))
    }

    /** Each profile takes its own images (0.3.3; 0.3.7: the Pixel image on the Fold only) and the check says which one the file is. */
    @Test
    fun identifiesWhichImageThePhoneTakes() {
        fun verified(i: ImageRef, p: PhoneProfile) = ImageIdentifier.identify(ImageFileCheck(i.gzName, i.gzBytes, i.gzSha256, i.gzBytes), p)
        // 0.4.27: Infinity-X, on every phone; 0.4.31: HyperOS after it, on every phone too.
        val ifx = Images.INFINITYX
        // 0.5.06: LineageOS 24 (the OnePlus 15 build) right after Infinity-X on every phone that offers it.
        val lineage = Images.LINEAGE24
        val hyper = Images.HYPEROS_LHASA
        val hyperHk = Images.HYPEROS_HONGKONG // 0.5.27: HyperOS 4 Global right after it, on the same phones
        // 0.4.33: Nothing OS on the Z Fold (F8U); 0.4.35 on every SVE + SME phone.
        val nothing = Images.NOTHING_METROID
        // 0.4.73: OriginOS 7 on the Snapdragon S25/S26 series and the Z Fold7/8 phones; 0.4.82 the Snapdragon S24 and S23 phones;
        // 0.4.83 the Exynos S24 and S24+.
        val origin = Images.ORIGINOS7
        val takes = mapOf(
            Profiles.F8U to listOf(n6, pixel, ifx, lineage, hyper, hyperHk, nothing, origin, Images.EVOX_GARNET, Images.ONEUI95),
            Profiles.S_ULTRA_8850 to listOf(xin, Images.PIXEL_KODIAK, ifx, lineage, hyper, hyperHk, nothing, origin, Images.PIXELOS_ONYX, Images.EVOX_GARNET, Images.PIXEL18_PANTHER, Images.ONEUI95),
            // 0.4.22: the Pixel 9 Pro XL image on the phones without SVE.
            Profiles.S_ULTRA_8750 to listOf(xin, Images.PIXEL_KOMODO, ifx, lineage, hyper, hyperHk, nothing, origin, Images.PIXELOS_ONYX, Images.EVOX_GARNET, Images.PIXEL18_PANTHER, Images.ONEUI95),
            Profiles.S_8750 to listOf(xin, Images.PIXEL_KOMODO, ifx, lineage, hyper, hyperHk, nothing, origin, Images.PIXELOS_ONYX, Images.EVOX_GARNET, Images.PIXEL18_PANTHER, Images.ONEUI95),
            Profiles.FOLD7 to listOf(n6, ifx, lineage, hyper, hyperHk, nothing, origin, Images.EVOX_GARNET, Images.ONEUI95),
            Profiles.S_PLUS_8750 to listOf(xin, Images.PIXEL_KOMODO, ifx, lineage, hyper, hyperHk, nothing, origin, Images.PIXELOS_ONYX, Images.EVOX_GARNET, Images.PIXEL18_PANTHER, Images.ONEUI95),
            Profiles.FOLD8 to listOf(n6, pixel, ifx, lineage, hyper, hyperHk, nothing, origin, Images.EVOX_GARNET, Images.ONEUI95),
            Profiles.S_8850 to listOf(xin, Images.PIXEL_KODIAK, ifx, lineage, hyper, hyperHk, nothing, origin, Images.PIXELOS_ONYX, Images.EVOX_GARNET, Images.PIXEL18_PANTHER, Images.ONEUI95),
            Profiles.S_ULTRA_8650 to listOf(xin, Images.PIXEL_KOMODO, ifx, lineage, hyper, hyperHk, nothing, origin, Images.PIXELOS_ONYX, Images.EVOX_GARNET, Images.PIXEL18_PANTHER, Images.ONEUI95), // 0.4.82
            // The S23's own LineageOS build right before the OnePlus 15 build, on the base S23 only.
            Profiles.S_8550 to listOf(xin, Images.PIXEL_KOMODO, ifx, Images.LINEAGE24_DM1Q, lineage, hyper, hyperHk, Images.OXYGEN16, nothing, origin, Images.HYPEROS_POPSICLE, Images.HYPEROS_MADRID, Images.COLOROS17_TWINTY4C, Images.COLOROS17_PYB110, Images.EVOX_TREBLE, Images.PIXELOS_ONYX, Images.EVOX_GARNET, Images.PIXEL18_PANTHER, Images.ONEUI95), // 0.4.82; 0.4.91 OxygenOS 16; 0.5.19 Nothing OS
            Profiles.S_9945 to listOf(xin, Images.PIXEL_KOMODO, ifx, lineage, hyper, hyperHk, nothing, origin, Images.PIXELOS_ONYX, Images.EVOX_GARNET, Images.PIXEL18_PANTHER, Images.ONEUI95), // 0.4.83
            Profiles.S_PLUS_9945 to listOf(xin, Images.PIXEL_KOMODO, ifx, lineage, hyper, hyperHk, nothing, origin, Images.PIXELOS_ONYX, Images.EVOX_GARNET, Images.PIXEL18_PANTHER, Images.ONEUI95), // 0.4.83
            Profiles.S_FE_9945 to listOf(xin, Images.PIXEL_KOMODO, ifx, lineage, hyper, hyperHk, Images.PIXELOS_ONYX, Images.EVOX_GARNET, Images.PIXEL18_PANTHER, Images.ONEUI95),
            Profiles.S_PLUS_8850 to listOf(xin, Images.PIXEL_KODIAK, ifx, lineage, hyper, hyperHk, nothing, origin, Images.PIXELOS_ONYX, Images.EVOX_GARNET, Images.PIXEL18_PANTHER, Images.ONEUI95),
            Profiles.S_PLUS_9965 to listOf(xin, Images.PIXEL_KODIAK, ifx, lineage, hyper, hyperHk, nothing, origin, Images.PIXELOS_ONYX, Images.EVOX_GARNET, Images.PIXEL18_PANTHER, Images.ONEUI95),
            Profiles.S_9965 to listOf(xin, Images.PIXEL_KODIAK, ifx, lineage, hyper, hyperHk, nothing, origin, Images.PIXELOS_ONYX, Images.EVOX_GARNET, Images.PIXEL18_PANTHER, Images.ONEUI95),
            Profiles.FLIP7 to listOf(xin, Images.PIXEL_KOMODO, ifx, lineage, hyper, hyperHk, Images.EVOX_GARNET, Images.ONEUI95),
            Profiles.A57 to listOf(xin, Images.PIXEL_KOMODO, ifx, lineage, hyper, hyperHk, Images.NOTHING_ASTEROIDS, Images.PIXELOS_ONYX, Images.EVOX_GARNET, Images.PIXEL18_PANTHER, Images.ONEUI95),
            Profiles.FLIP5 to listOf(xin, Images.PIXEL_KOMODO, ifx, lineage, hyper, hyperHk, Images.OXYGEN16, nothing, origin, Images.PIXELOS_ONYX, Images.EVOX_GARNET, Images.ONEUI95), // 0.5.54 Nothing, OxygenOS, PixelOS; 0.5.46 OriginOS; 0.5.57 Evolution X
            Profiles.FLIP8 to listOf(xin, Images.PIXEL_KODIAK, ifx, lineage, hyper, hyperHk, nothing, Images.EVOX_GARNET, Images.ONEUI95),
            Profiles.A36 to listOf(xin, ifx, lineage, hyper, hyperHk, Images.NOTHING_ASTEROIDS, Images.PIXELOS_ONYX, Images.EVOX_GARNET, Images.ANDROID18_GSI, Images.PIXEL18_PANTHER, Images.ONEUI95), // 0.4.57: no Pixel 9 Pro XL on ARMv8.2; 0.5.15: Nothing OS (A series); 0.5.35: PixelOS
        )
        for ((p, good) in takes) {
            assertEquals(p.id, good, p.images())
            for (i in Images.ALL) {
                val r = verified(i, p)
                if (i in good) {
                    assertEquals("${p.id} ${i.id}", ImageState.VERIFIED, r.state)
                    assertEquals(i, r.image)
                    assertEquals("${i.shortName} image verified", r.finding.title)
                    assertTrue(r.finding.detail.startsWith(i.label))
                } else {
                    assertEquals("${p.id} ${i.id}", ImageState.WRONG_FOR_PHONE, r.state)
                    assertEquals(Level.BLOCK, r.finding.level)
                }
            }
        }
        // By size first: the Pixel file before Check file.
        val sized = ImageIdentifier.identify(ImageFileCheck(pixel.gzName, pixel.gzBytes), Profiles.F8U)
        assertEquals(ImageState.NOT_CHECKED, sized.state)
        assertEquals(pixel, sized.image)
        assertTrue(sized.finding.detail.contains("Pixel 11 Fold image"))
        // The Pixel size with the Find N6 hash: damaged, not the Find N6 image.
        val mixed = ImageIdentifier.identify(ImageFileCheck(null, pixel.gzBytes, n6.gzSha256, pixel.gzBytes), Profiles.F8U)
        assertEquals(ImageState.DAMAGED, mixed.state)
        assertEquals(pixel, mixed.image)
        // Nothing picked: what the phone takes.
        assertEquals(
            "Z Fold (F8U) takes the Find N6 image (OneOS_ColorOS17_FindN6_Global.img.gz) or the Pixel 11 Fold image " +
                "(OneOS_Pixel11Fold_Full_ZFold8.img.gz) or the Infinity-X image (OneOS_InfinityX_FindX9Ultra.img.gz) or the OnePlus 15 image (OneOS_LineageOS24_OnePlus15.img.gz) or the Xiaomi 18 Fold image " +
                "(OneOS_HyperOS_Xiaomi18Fold_ZFold8.img.gz) or the HyperOS 4 Global image (OneOS_HyperOS4_Global.img.gz) or the Nothing OS image (OneOS_NothingOS5_Metroid.img.gz) " +
                "or the OriginOS 7 image (OneOS_OriginOS7_PD2609MA.img.gz) or the Evolution X image (OneOS_EvolutionX17_RedmiNote13Pro.img.gz) or the Galaxy S26 Ultra image (OneOS_OneUI9.5b2_S26Ultra.img.gz)",
            ImageIdentifier.accepts(Profiles.F8U),
        )
        assertEquals(
            "Galaxy S26 Ultra takes the Find X9 Ultra IN (Nov) image (OneOS_ColorOS17_FindX9Ultra_IN_1105.img.gz) " +
                "or the Pixel 11 Pro image (OneOS_Pixel11Pro_Full_S26U.img.gz) " +
                "or the Infinity-X image (OneOS_InfinityX_FindX9Ultra.img.gz) or the OnePlus 15 image (OneOS_LineageOS24_OnePlus15.img.gz) or the Xiaomi 18 Fold image (OneOS_HyperOS_Xiaomi18Fold_ZFold8.img.gz) " +
                "or the HyperOS 4 Global image (OneOS_HyperOS4_Global.img.gz) or the Nothing OS image (OneOS_NothingOS5_Metroid.img.gz) or the OriginOS 7 image (OneOS_OriginOS7_PD2609MA.img.gz) or the PixelOS image (OneOS_PixelOS17_POCOF7.img.gz) or the Evolution X image (OneOS_EvolutionX17_RedmiNote13Pro.img.gz) or the Pixel 18 image (OneOS_Pixel7_Android18_DP21.img.gz) or the Galaxy S26 Ultra image (OneOS_OneUI9.5b2_S26Ultra.img.gz)",
            ImageIdentifier.accepts(Profiles.S_ULTRA_8850),
        )
    }

    /** Two images of one size (not the case today): the SHA-256 decides, and a match the phone does not take is refused. */
    @Test
    fun theHashDecidesBetweenImagesOfOneSize() {
        val twin = pixel.copy(id = "pixel-twin", shortName = "Twin", gzSha256 = "1".repeat(64))
        val images = Images.ALL + twin
        val p = Profiles.F8U
        assertEquals(ImageState.VERIFIED, ImageIdentifier.identify(ImageFileCheck(null, pixel.gzBytes, pixel.gzSha256, pixel.gzBytes), p, images).state)
        val other = ImageIdentifier.identify(ImageFileCheck(null, twin.gzBytes, twin.gzSha256, twin.gzBytes), p, images)
        assertEquals(ImageState.WRONG_FOR_PHONE, other.state)
        assertEquals(twin, other.image)
        val accepts = p.copy(choices = p.choices + ImageChoice(twin.id, PackageSets.ID_PIXEL_F8U, false))
        assertEquals(twin, ImageIdentifier.identify(ImageFileCheck(null, twin.gzBytes, twin.gzSha256, twin.gzBytes), accepts, images).image)
    }

    /** "Use the image already on this phone": the stage's system.raw, by size and (root's record) SHA-256. */
    @Test
    fun imageAlreadyOnThePhone() {
        fun staged(bytes: Long?, sha: String? = null, p: PhoneProfile = Profiles.F8U) = ImageIdentifier.identifyStaged(StagedRaw(bytes, sha), p)

        // The size is enough to prepare: root hashes it in keep-raw.
        val sized = staged(pixel.rawBytes)
        assertEquals(ImageState.NOT_CHECKED, sized.state)
        assertEquals(Level.OK, sized.finding.level)
        assertEquals(pixel, sized.image)
        assertEquals("Pixel 11 Fold image already on this phone", sized.finding.title)
        assertEquals(ImageState.VERIFIED, staged(pixel.rawBytes, pixel.rawSha256).state)
        assertEquals(ImageState.VERIFIED, staged(n6.rawBytes, n6.rawSha256).state)
        assertEquals(n6, staged(n6.rawBytes, n6.rawSha256.uppercase()).image)
        // Root staged another image of that size.
        val other = staged(n6.rawBytes, "2".repeat(64))
        assertEquals(ImageState.DAMAGED, other.state)
        assertEquals(Level.BLOCK, other.finding.level)
        // An image this phone does not take: BLOCK naming what it takes.
        val cnOnFold = staged(xin.rawBytes)
        assertEquals(ImageState.WRONG_FOR_PHONE, cnOnFold.state)
        assertEquals(Level.BLOCK, cnOnFold.finding.level)
        assertTrue(cnOnFold.finding.detail.contains("Find X9 Ultra IN (Nov) image; Z Fold (F8U) takes the Find N6 image"))
        val n6OnS26 = staged(n6.rawBytes, n6.rawSha256, Profiles.S_ULTRA_8850)
        assertEquals(ImageState.WRONG_FOR_PHONE, n6OnS26.state)
        assertTrue(n6OnS26.finding.detail, n6OnS26.finding.detail.contains("Galaxy S26 Ultra takes the Find X9 Ultra IN (Nov) image (OneOS_ColorOS17_FindX9Ultra_IN_1105.img.gz) or the Pixel 11 Pro image"))
        val pixelOnS26 = staged(pixel.rawBytes, pixel.rawSha256, Profiles.S_ULTRA_8850)
        assertEquals(ImageState.WRONG_FOR_PHONE, pixelOnS26.state)
        assertEquals(pixel, pixelOnS26.image)
        // Nothing there, or not a OneOS image.
        assertEquals(Level.BLOCK, staged(null).finding.level)
        assertEquals(ImageState.UNKNOWN, staged(123L).state)
        assertEquals(Level.BLOCK, staged(123L).finding.level)
    }

    @Test
    fun unpackedUnknownAndSizeless() {
        val raw = id(ImageFileCheck("oneos-coloros-xin.img", xin.rawBytes))
        assertEquals(ImageState.UNCOMPRESSED, raw.state)
        assertEquals(Level.BLOCK, raw.finding.level)

        val other = id(ImageFileCheck("holiday.mp4", 123_456_789))
        assertEquals(ImageState.UNKNOWN, other.state)
        assertEquals(Level.BLOCK, other.finding.level)
        assertTrue(other.finding.detail.contains(xin.gzName))

        // A remembered .gz of a retired image: named, and not called "not a OneOS image".
        val oldGz = ImageIdentifier.identify(ImageFileCheck(old.gzName, old.gzBytes), Profiles.S_ULTRA_8850, retiredImages = listOf(old))
        assertEquals(ImageState.UNKNOWN, oldGz.state)
        assertEquals(ImageIdentifier.R_RETIRED, oldGz.finding.reason)
        assertEquals("Image no longer supported", oldGz.finding.title)
        assertTrue(oldGz.finding.detail, oldGz.finding.detail.contains("Find X8 Ultra") && oldGz.finding.detail.contains(xin.gzName))
        val oldRaw = ImageIdentifier.identifyStaged(StagedRaw(old.rawBytes), Profiles.S_ULTRA_8850, retiredImages = listOf(old))
        assertEquals(ImageIdentifier.R_RAW_NOT_OURS, oldRaw.finding.reason)
        assertTrue(oldRaw.finding.detail, oldRaw.finding.detail.contains("Find X8 Ultra"))

        val sizeless = id(ImageFileCheck(null, null))
        assertEquals(ImageState.UNKNOWN, sizeless.state)
        assertEquals(Level.BLOCK, sizeless.finding.level)

        // Without a profile the right-phone check is skipped (the profile gate refuses that phone).
        assertEquals(ImageState.VERIFIED, id(ImageFileCheck(null, n6.gzBytes, n6.gzSha256, n6.gzBytes), profile = null).state)
    }

    /** The redesign's display fields: every image has a name and a card line; a phone never offers two that read the same. */
    @Test
    fun displayNames() {
        for (i in Images.ALL) {
            assertTrue(i.id, i.name.isNotBlank())
            assertTrue(i.id, i.blurb.isNotBlank())
            assertTrue(i.id, i.displayName.startsWith(i.name))
            assertTrue(i.id, i.displayName.endsWith("(Android ${AndroidRelease.name(i.sdk)})"))
            i.downloadUrl?.let { assertTrue(i.id, it.startsWith("https://")) }
        }
        for (p in Profiles.BUILT_IN) {
            val shown = p.images().map { it.name to it.variant }
            assertEquals(p.id, shown.size, shown.toSet().size)
            val names = p.images().map { Images.systemName(it, p) }
            assertEquals(p.id, names.size, names.toSet().size)
            assertTrue(p.id, p.recommended != null)
        }
        assertEquals("ColorOS 17 · Find N6 global build (Android 17)", n6.displayName)
        assertEquals("Pixel 11 Fold", pixel.nameWithVariant)
        assertEquals("Pixel 11 Fold (Android 17)", pixel.displayName)
        assertEquals("Pixel 11 Fold", Images.systemName(pixel, Profiles.F8U))
        // {system}: the name, with the variant only when the phone takes another of that name
        // (the Fold takes ColorOS 17 and Pixel 11 Fold; from 0.4.11 the bar phones take two ColorOS 17 builds).
        assertEquals("ColorOS 17", Images.systemName(n6))
        assertEquals("ColorOS 17", Images.systemName(n6, Profiles.F8U))
        // 0.5.10: the bar phones take one ColorOS 17 build again (the November update), so no variant shows.
        assertEquals("ColorOS 17", Images.systemName(xin, Profiles.S_ULTRA_8850))
        assertEquals("Find X9 Ultra", Images.shortName("coloros17-findx9u"))
        val twin = Profiles.F8U.copy(choices = Profiles.F8U.choices + ImageChoice(xin.id, PackageSets.ID_X9U_IN_1105_SULTRA, false))
        assertEquals("ColorOS 17 · Find N6 global build", Images.systemName(n6, twin))
        assertEquals("the other system", Images.systemName(null))
        // The Fold's recommended system is the one that has run on it.
        assertEquals(Images.ID_FIND_N6, Profiles.F8U.recommended!!.imageId)
        assertEquals(Images.ID_FIND_X9U_IN_1105, Profiles.S_ULTRA_8850.recommended!!.imageId)
    }

    @Test
    fun everyBlockHasAReason() {
        val checks = listOf(
            ImageFileCheck(null, null),
            ImageFileCheck("x", 12345),
            ImageFileCheck("x", n6.rawBytes),
            ImageFileCheck("x", xin.gzBytes),
            ImageFileCheck("x", n6.gzBytes),
            ImageFileCheck("x", n6.gzBytes, "0".repeat(64), n6.gzBytes),
            ImageFileCheck("x", old.gzBytes),
        )
        for (c in checks) {
            val f = ImageIdentifier.identify(c, Profiles.F8U, retiredImages = listOf(old)).finding
            if (f.level == Level.BLOCK) assertTrue("$c", f.reason != null)
        }
        for (raw in listOf(StagedRaw(null), StagedRaw(1), StagedRaw(xin.rawBytes), StagedRaw(n6.rawBytes, "0".repeat(64)))) {
            val f = ImageIdentifier.identifyStaged(raw, Profiles.F8U).finding
            if (f.level == Level.BLOCK) assertTrue("$raw", f.reason != null)
        }
    }
}
