package com.fahadali.oneos.ui

class OneOsApplication : android.app.Application() {
    init {
        // Tester builds (-Poneos.a17OnA16=true) only. Here, in the constructor, because the findings provider is
        // created before onCreate and Profiles.BUILT_IN is built from the flag the first time anything reads it.
        com.fahadali.oneos.core.model.Experimental.hostSdk = android.os.Build.VERSION.SDK_INT
        com.fahadali.oneos.core.model.Experimental.a17OnA16 = com.fahadali.oneos.BuildConfig.A17_ON_A16
        com.fahadali.oneos.core.model.Experimental.colorOsOnA16 = com.fahadali.oneos.BuildConfig.COLOROS_ON_A16
        com.fahadali.oneos.core.model.Experimental.aospOnA16 = com.fahadali.oneos.BuildConfig.AOSP_ON_A16
    }

    override fun onCreate() {
        super.onCreate()
        // Owner's decision, 2026-11-17: the build type sets the battery limits; first, before any gate reads them.
        com.fahadali.oneos.core.model.SwitchGates.setBatteryLimits(
            com.fahadali.oneos.BuildConfig.GATE_BATTERY_MIN_PERCENT, com.fahadali.oneos.BuildConfig.GATE_BATTERY_MAX_TENTHS_C,
        )
        com.fahadali.oneos.AppText.init(this)
        androidx.appcompat.app.AppCompatDelegate.setDefaultNightMode(androidx.appcompat.app.AppCompatDelegate.MODE_NIGHT_FOLLOW_SYSTEM)
    }
}
