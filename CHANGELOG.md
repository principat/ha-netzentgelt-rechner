## [1.3.1](https://github.com/principat/ha-netzentgelt-rechner/compare/v1.3.0...v1.3.1) (2026-12-22)


### Bug Fixes

* treat negative load/PV hours as 0 instead of discarding the day ([48807a5](https://github.com/principat/ha-netzentgelt-rechner/commit/48807a5a74fa4ba619b48378b71c98c9320d22d9))

# [1.3.0](https://github.com/principat/ha-netzentgelt-rechner/compare/v1.2.0...v1.3.0) (2026-12-21)


### Features

* load/PV profile mode, storage carry-over across midnight, window tariff ([0192a3f](https://github.com/principat/ha-netzentgelt-rechner/commit/0192a3f0e0c47f23bd3fe8cfe22003d264dadffe))

# [1.2.0](https://github.com/principat/ha-netzentgelt-rechner/compare/v1.1.1...v1.2.0) (2026-10-13)


### Features

* remember 'show help expanded' for all topics of an instance ([f3c65de](https://github.com/principat/ha-netzentgelt-rechner/commit/f3c65def722a62ed467547e415e339704959b89d))
* topic menus with their sensors, fees in the tariff overview, power in kW ([469d1ba](https://github.com/principat/ha-netzentgelt-rechner/commit/469d1babae4e9e41c155c0d2ce08598356148dae))

## [1.1.1](https://github.com/principat/ha-netzentgelt-rechner/compare/v1.1.0...v1.1.1) (2026-10-13)


### Bug Fixes

* use lowercase translation keys for the stage selector ([b2f43b5](https://github.com/principat/ha-netzentgelt-rechner/commit/b2f43b5c7c4d93615cdf44fc2acf19e8a1a987ef))

# [1.1.0](https://github.com/principat/ha-netzentgelt-rechner/compare/v1.0.0...v1.1.0) (2026-10-13)


### Bug Fixes

* render the help block with a BooleanSelector and drop plant-specific source defaults ([0e343c6](https://github.com/principat/ha-netzentgelt-rechner/commit/0e343c62ba4d3d9199cfb711a1706e92938a3100))
* use "nutzbare Speicherkapazität" instead of "verschiebbarer Speicher" ([c2038ed](https://github.com/principat/ha-netzentgelt-rechner/commit/c2038eda9369744e76a2af32b4d744b0431e75e4))


### Features

* add an inputs dialog with a collapsed help block for every field ([e20ad4c](https://github.com/principat/ha-netzentgelt-rechner/commit/e20ad4c5e81a07d92cc868386a5531882da2cc28))
* allow several instances with a global single-flight ([bde8b3e](https://github.com/principat/ha-netzentgelt-rechner/commit/bde8b3e95add83fdb261d0cc581cdcf3ccd3feab))
* limit storage charging and discharging by the grid connection power ([0b6413b](https://github.com/principat/ha-netzentgelt-rechner/commit/0b6413b47e9ca5ddd9262a1729e9c2cb4297e6ea))
* replace quarterly time windows with a tariff window list ([938bfa5](https://github.com/principat/ha-netzentgelt-rechner/commit/938bfa502a38b87fc966e8f2869249f11a72de61))

# 1.0.0 (2026-10-11)


### Features

* initial release of Netzentgelt-Rechner ([dbd8339](https://github.com/principat/ha-netzentgelt-rechner/commit/dbd8339bf1fc1116864317ca9cad0a2a24456e5b))
