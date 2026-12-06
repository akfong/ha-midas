# MIDAS (California Energy Prices)
![MIDAS integration logo](https://brands.home-assistant.io/midas/logo.png)  

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-orange.svg?style=for-the-badge)](https://github.com/hacs/integration)
[![downloads](https://shields.io/github/downloads/akfong/ha-midas/latest/total?style=for-the-badge)](https://github.com/akfong/ha-midas)
[![version](https://shields.io/github/v/release/akfong/ha-midas?style=for-the-badge)](https://github.com/akfong/ha-midas)
[![Latest Release](https://img.shields.io/badge/dynamic/json?style=for-the-badge&color=41BDF5&logo=home-assistant&label=integration%20usage&suffix=%20installs&cacheSeconds=15600&url=https://analytics.home-assistant.io/custom_integrations.json&query=$.midas.total)](https://analytics.home-assistant.io/custom_integrations.json)

**This project is not endorsed or approved by the California Energy Commission.**

Custom integration to get the current electricity price and other data for many California electric bills from the California energy regulator's electricity price API MIDAS.

If your electric bill has a **RIN QR Code** on it, you can use this integration to get your current electricity price.

## Installation

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=akfong&repository=ha-midas&category=Integration)

To install this integration, add this GitHub Repo to the HACS Custom Repositories, or click the badge above.

## Configuration

Configuration is done in the UI, please follow the steps below for guidance. No MIDAS account is needed: the integration reads the public MIDAS price data anonymously.

1. Add the integration in the `Devices & services` section or click this add link:  
[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=midas)
2. Enter one or more Rate IDs to monitor, obtained from the QR code on your electric bill.  
  ![Config step 1: Enter Rate IDs to monitor](.pictures/config-step3.png)
3. A device will be created for each Rate ID entered.  
  ![Config step 2: Devices are created for each entered RID](.pictures/config-step4.png)

To change which Rate IDs are monitored later, use **Reconfigure** on the MIDAS integration.

These entities can be used in the Energy dashboard to set prices, in automations to help conserve energy when prices will increase soon, and more!  
![Price entities being used in the Energy dashboard for price tracking](.pictures/energy-dashboard-usage.png)
![Tariff name entity being used in an automation for taking actions when peak usage starts](.pictures/automation-usage.png)

## Price forecast
Each Rate ID's **current price** sensor has a `forecast` attribute: the price for each of the next 24 hours, starting with the hour in progress.

```yaml
forecast:
  - start: "2026-12-06T07:00:00-08:00"
    price: 0.10044
  - start: "2026-12-06T08:00:00-08:00"
    price: 0.10044
  # ... 24 entries in all
```

An hour with no published price has `price: null`, so the lists of two Rate IDs always line up hour for hour and can be added together (for example a delivery rate and a CCA generation rate). The forecast is left out of the recorder, so it does not grow your database; it is only available on the live state.

Example template counting the hours in the next 12 that cost $0.30/kWh or more:

```jinja
{{ state_attr('sensor.usca_xxxx_0000_0000_current_energy_price', 'forecast')[:12]
   | selectattr('price', 'ge', 0.30) | list | count }}
```

## Setup recommendations
I recommend placing the MIDAS price entities inside a "Combine the state of several sensors" helper. This can help resolve the following issues and make your steup more resilient:
* If you're a Community Choice Aggregation (CCA) customer you have 2 RINs. Combine them with a Sum type to get a single entity that has your true per-kWh cost.
* If you ever change your electricity plan, like moving from one time-of-use plan to another or buying an electric vehicle or solar panels, placing your price sensors inside a helper will let you keep your energy dashboard history and replace the source sensor when your plan updates.
* Your electricity company can update your RIN at any time even if the amount you actually pay stays the same. If that happens, you'll need to update which RINs this integration provides which may cause the loss of the old rate's data.

## How prices are kept up to date
* Prices are downloaded once an hour. MIDAS publishes them days in advance, and each sensor switches to the next price at the exact moment a tariff changes over.
* Tariffs are published with whole-second end times (for example `17:00:00` to `17:59:59`). Each tariff is treated as lasting until the next one starts, so there is no moment between tariffs where the price is missing.
* If an hourly download fails, the sensors keep showing the prices downloaded earlier for as long as those cover the current time. A sensor only becomes unavailable when there is no published price for its point in time.
* If you monitor more than one Rate ID and only some of them fail to download, the others still update and the failed ones keep their earlier prices. A warning is logged for each Rate ID that could not be refreshed.
* If a Rate ID has no current price at all, a repair is raised for it under **Settings → System → Repairs**.

## Contributions are welcome!

If you want to contribute to this please read the [Contribution guidelines](CONTRIBUTING.md)

<!-- ## About the logo
The logo for this integration was created specifically for it because the MIDAS API itself does not have a logo. The California Energy Commission (CEC), the organization that runs MIDAS, use their logo to refer to the MIDAS API and require specific permission to use their logo anywhere outside of their website.

The California outline is [Designed by Freepik](https://www.freepik.com/free-vector/flat-design-usa-states-outline-map_25000452.htm)
The lightning bolt is from [FontAwesome](https://fontawesome.com/icons/bolt-lightning)
The font is [Asap Condensed](https://fonts.google.com/specimen/Asap+Condensed) -->

