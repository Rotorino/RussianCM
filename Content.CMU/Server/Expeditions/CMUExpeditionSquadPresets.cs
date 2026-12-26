namespace Content.Server.CMU14.Expeditions;

public sealed partial class CMUExpeditionAgentSystem
{
    // Execution and completion use the same catalog, including repeatable mixed compositions.
    private static readonly Dictionary<string, string[]> SquadPresets = new(StringComparer.OrdinalIgnoreCase)
    {
        ["rifleman"] = ["CMUExpeditionScavenger", "CMUExpeditionScavengerRich", "CMUExpeditionScavengerScout"],
        ["regular"] = ["CMUExpeditionScavenger"],
        ["poor"] = ["CMUExpeditionScavengerPoor"],
        ["rich"] = ["CMUExpeditionScavengerRich"],
        ["scout"] = ["CMUExpeditionScavengerScout"],
        ["assault"] = ["CMUExpeditionScavengerAssault", "CMUExpeditionScavengerBreacher"],
        ["support"] = ["CMUExpeditionScavengerSupport", "CMUExpeditionScavengerMachinegunner"],
        ["marksman"] = ["CMUExpeditionScavengerMarksman", "CMUExpeditionScavengerSniper", "CMUExpeditionScavengerVeteran"],
        ["sniper"] = ["CMUExpeditionScavengerSniper"],
        ["rocketeer"] = ["CMUExpeditionScavengerRocketeer"],
        ["medic"] = ["CMUExpeditionScavengerMedic"],
        ["breacher"] = ["CMUExpeditionScavengerBreacher"],
        ["skirmisher"] = ["CMUExpeditionScavengerSkirmisher"],
        ["machinegunner"] = ["CMUExpeditionScavengerMachinegunner"],
        ["veteran"] = ["CMUExpeditionScavengerVeteran"],
        ["mixed"] = ["CMUExpeditionScavengerVeteran", "CMUExpeditionScavengerMachinegunner", "CMUExpeditionScavengerMedic",
            "CMUExpeditionScavengerBreacher", "CMUExpeditionScavengerRocketeer", "CMUExpeditionScavengerScout",
            "CMUExpeditionScavengerAssault", "CMUExpeditionScavengerMarksman", "CMUExpeditionScavengerSkirmisher"],
        ["specialists"] = ["CMUExpeditionScavengerSupport", "CMUExpeditionScavengerAssault", "CMUExpeditionScavengerMarksman",
            "CMUExpeditionScavengerRocketeer", "CMUExpeditionScavengerMedic", "CMUExpeditionScavengerBreacher"],
        ["medical"] = ["CMUExpeditionScavengerMedic", "CMUExpeditionScavengerSupport",
            "CMUExpeditionScavengerAssault", "CMUExpeditionScavenger"],
        ["raiders"] = ["CMUExpeditionScavengerBreacher", "CMUExpeditionScavengerSkirmisher",
            "CMUExpeditionScavengerAssault", "CMUExpeditionScavengerSupport", "CMUExpeditionScavengerMedic"],
        ["fireteam"] = ["CMUExpeditionScavengerVeteran", "CMUExpeditionScavengerMachinegunner",
            "CMUExpeditionScavengerSkirmisher", "CMUExpeditionScavengerMedic", "CMUExpeditionScavengerMarksman"],
        ["patrol"] = ["CMUExpeditionScavengerScout", "CMUExpeditionScavenger", "CMUExpeditionScavengerMedic",
            "CMUExpeditionScavengerSkirmisher", "CMUExpeditionScavengerSupport", "CMUExpeditionScavengerRocketeer"],
        ["defense"] = ["CMUExpeditionScavengerMachinegunner", "CMUExpeditionScavengerMarksman", "CMUExpeditionScavengerMedic",
            "CMUExpeditionScavengerBreacher", "CMUExpeditionScavengerRocketeer", "CMUExpeditionScavengerVeteran"],
    };

    // The GM can mix individual roles without entering prototype IDs.
    private static readonly string[] PanelRoles =
    [
        "regular", "scout", "medic", "breacher", "machinegunner", "sniper", "rocketeer",
        "veteran", "skirmisher", "assault", "marksman", "support", "poor", "rich",
    ];

    private static readonly string[] PanelSquadVariants =
    [
        "mixed", "fireteam", "patrol", "defense", "raiders", "medical",
        "specialists", "rifleman", .. PanelRoles,
    ];

    public static IEnumerable<string> SquadVariants => SquadPresets.Keys;
    public static bool IsSquadVariant(string variant) => SquadPresets.ContainsKey(variant);
}
