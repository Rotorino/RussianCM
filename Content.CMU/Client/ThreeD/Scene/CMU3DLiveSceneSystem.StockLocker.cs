using System.Collections.Generic;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private static readonly Dictionary<string, (string Base, string Door, bool Secure)> StockLockerStates = new()
    {
        ["CMU3DMapStockLockerClosetChefFilled"] = ("generic", "black_door", false),
        ["CMU3DMapStockLockerClosetRadiationSuitFilled"] = ("eng", "eng_rad_door", false),
        ["CMU3DMapStockLockerLockerAtmosphericsFilledHardsuit"] = ("atmos", "atmos_door", true),
        ["CMU3DMapStockLockerLockerBotanistFilled"] = ("hydro", "hydro_door", true),
        ["CMU3DMapStockLockerLockerChemistryFilled"] = ("med", "chemical_door", true),
        ["CMU3DMapStockLockerLockerChiefEngineerFilledHardsuit"] = ("ce", "ce_door", true),
        ["CMU3DMapStockLockerLockerChiefMedicalOfficerFilledHardsuit"] = ("cmo", "cmo_door", true),
        ["CMU3DMapStockLockerLockerEngineerFilledHardsuit"] = ("eng_secure", "eng_secure_door", true),
        ["CMU3DMapStockLockerLockerQuarterMasterFilled"] = ("qm", "qm_door", true),
        ["CMU3DMapStockLockerLockerResearchDirectorFilledHardsuit"] = ("rd", "rd_door", true),
        ["CMU3DMapStockLockerLockerScienceFilled"] = ("science", "science_door", true),
        ["CMU3DMapStockLockerWardrobeBotanistFilled"] = ("generic", "green_door", false),
        ["CMU3DMapStockLockerWardrobeChemistryFilled"] = ("generic", "white_door", false),
        ["CMU3DMapStockLockerWardrobeRoboticsFilled"] = ("generic", "black_door", false),
    };
}
