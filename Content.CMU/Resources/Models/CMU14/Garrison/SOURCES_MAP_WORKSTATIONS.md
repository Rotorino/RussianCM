# Stock workstation cabinets

The four directional shells, screens and key markings use `Structures/Machines/computers.rsi` under CC-BY-SA-3.0.

Taken from tgstation at commit https://github.com/tgstation/tgstation/commit/bd6873fd4dd6a61d7e46f1d75cd4d90f64c40894. comm_syndie made by Veritius, based on comm. teleporters_station & teleporters_syndicate by TheShuEd. generic_panel_open made by Errant, commit https://github.com/space-wizards/space-station-14/pull/32273, comms_wizard and wizard_key by ScarKy0, request- variants transfer made by EmoGarbage404 (github), xenorobot by Samuka-C (github), ai-fixer-progress and -purge sprites made by chromiumboy, generic_syndie_keys and request-syndie modified from generic_keys and request by SlamBamActionman

`Tools/three_d/author_map_workstations.py` composites the body, keyboard, powered screen and key markings
in stock layer order at the RSI frame delays. The dark scene retains the key markings without the screen.
The cabinet depths and 19-pixel vertical scale are inferred. Power is a preview in saved scenes.
Live selection follows the actual visible layers and shaders. Open service panels and alternate screens
stay with the sprite renderer. The directional window fit narrows its web around a co-located cabinet.

| Screen | Key lights | Prototype owners |
| --- | --- | --- |
| aiupload | generic_keys | StationAiUploadComputer |
| alert-0 | atmos_key | ComputerAlert |
| allocate | generic_keys | ComputerFundingAllocation |
| artifact | tech_key | ComputerAnalysisConsole |
| bounty | tech_key | ComputerCargoBounty |
| cameras | tech_key | ComputerSurveillanceCameraMonitor, ComputerSurveillanceWirelessCameraMonitor |
| comm | generic_keys | ComputerComms |
| comm_syndie | syndie_key | SyndicateComputerComms |
| crew | med_key | ComputerCrewMonitoring |
| dna | generic_keys | ComputerCloningConsole |
| generic | generic_keys | BaseComputer, BaseComputerAiAccess, ComputerEmergencyShuttle, ComputerStationRecords, computerBodyScanner |
| id | id_key | ComputerId |
| medcomp | med_key | ComputerMedicalRecords |
| mining | tech_key | ComputerSalvageExpedition |
| power_monitor | power_key | ComputerPowerMonitoring |
| rdcomp | rd_key | ComputerResearchAndDevelopment |
| request | generic_keys | ComputerCargoOrders |
| request-eng | generic_keys | ComputerCargoOrdersEngineering |
| request-med | generic_keys | ComputerCargoOrdersMedical |
| request-sci | generic_keys | ComputerCargoOrdersScience |
| request-sec | generic_keys | ComputerCargoOrdersSecurity |
| request-srv | generic_keys | ComputerCargoOrdersService |
| robot | rd_key | ComputerRoboticsControl |
| salvjob | generic_keys | ComputerSalvageJobBoard |
| service | service_keys | ComputerMassMedia |
| shuttle | generic_keys | ComputerShuttle, ComputerShuttleCargo |
| solar_screen | generic_keys | ComputerRadar, ComputerSolarControl |
| syndishuttle | syndie_key | ComputerShuttleSyndie |
| tank | atmos_key | ComputerAtmosMonitoring |
| transfer | generic_keys | ComputerPalletConsole |
