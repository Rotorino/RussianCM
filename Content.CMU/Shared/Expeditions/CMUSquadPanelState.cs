using System.Numerics;
using Content.Shared.Eui;
using Robust.Shared.Serialization;

namespace Content.Shared.CMU14.Expeditions;

public static class CMUSquadNames
{
    public static readonly string[] Units =
    [
        "auto", "none", "uscm", "rmc", "upp", "lacn", "bear", "pmc", "weyu", "clf", "cmb", "cmbciu",
        "ccaf", "uacg", "hazops", "vaipo", "prodigy",
    ];

    public static string Label(string unit) => unit is "auto" or "none" or "prodigy"
        ? Loc.GetString($"cmu-ai-{unit}") : unit.ToUpperInvariant();
}

[Serializable, NetSerializable]
public sealed class CMUSquadPanelState : EuiStateBase
{
    public List<CMUSquadSummary> Squads = new();
    public List<CMUSquadMemberView> Members = new();
    public List<string> Variants = new();
    public List<string> Roles = new();
    public List<CMUFocusOption> Positions = new();
    public NetEntity? Member;
    public List<string> Outfits = new();
    public List<string> Doctrines = new();
    public List<string> Factions = new();
    public List<CMUFocusOption> FocusOptions = new();
    public NetEntity? Focus;
    public NetEntity? Selected;
    public string Status = "";
    public string Friendlies = "default";
    public string Targets = "default";
    public string Overview = "";
    public string CurrentDoctrine = "balanced";
    public bool AutomaticPatrol;
    public bool Coordinating;
    public int AimSkillPercent = 65;
}

[Serializable, NetSerializable]
public sealed record CMUFocusOption(NetEntity Body, string Label);

[Serializable, NetSerializable]
public sealed record CMUSquadSummary(NetEntity Root, string Label);

[Serializable, NetSerializable]
public sealed record CMUSquadMemberView(NetEntity Entity, string Name, int Map, Vector2 Position,
    Vector2? Target, Vector2? Destination, Vector2? Cover, List<Vector2> Route, List<Vector2> RejectedCover,
    string Summary, string Detail, bool Active, bool Injured,
    string Order = "", string Tactic = "", string TacticReason = "", string Action = "", string Status = "", bool Recorded = false, string Role = "");

[Serializable, NetSerializable]
public enum CMUSquadPanelAction : byte
{
    Refresh, Select, Spawn, Move, Guard, Hold, Regroup, PatrolAdd, PatrolStart, PatrolStop,
    Resupply, Doctrine, Friendly, Target,
    PatrolClear, AutoPatrol, Cooperation,
    AimSkill,
    Assault, Focus, ClearFocus, Resume,
}

[Serializable, NetSerializable]
public sealed class CMUSquadPanelMessage : EuiMessageBase
{
    public CMUSquadPanelAction Action;
    public NetEntity? Root;
    public NetEntity? Member;
    public NetEntity? PositionOf;
    public List<string> Composition = new();
    public List<string> Kits = new();
    public NetEntity? Focus;
    public string Value = "";
    public int Count = 3;
    public string Variant = "mixed";
    public string Outfit = "scavenger";
    public string NameUnit = "auto";
    public string Doctrine = "balanced";
    public bool Here = true;
    public int Map;
    public float X;
    public float Y;
    public string Facing = "auto";
    public bool Enabled;
    public int AimSkillPercent = 65;
}
