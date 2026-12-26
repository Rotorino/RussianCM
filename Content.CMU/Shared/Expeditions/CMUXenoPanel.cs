using System.Numerics;
using Content.Shared.Eui;
using Robust.Shared.Serialization;

namespace Content.Shared.CMU14.Expeditions;

[Serializable, NetSerializable]
public enum CMUXenoOrder : byte
{
    Refresh, Select, Deploy, Reinforce, Rally, Assault, Guard, Fortify, Release, Dismiss, SetZone, FallBack, ClearZone,
}

[Serializable, NetSerializable]
public sealed class CMUXenoPanelMessage : EuiMessageBase
{
    public static readonly int[] Radii = [8, 14, 22, 40, 64, 96];
    public static readonly string[] Layouts = ["Auto", "Pinwheel", "Switchback", "Bastion", "Compact"];

    public CMUXenoOrder Order;
    public int Pack;
    public int Count;
    public string Caste = "";
    public string Layout = "";
    public int Radius = 14;
    public bool BuildZone = true;
    public bool Patrol;
    public bool Here = true;
    public int Map;
    public float X;
    public float Y;
}

[Serializable, NetSerializable]
public sealed record CMUXenoPackLabel(int Number, string Label);

[Serializable, NetSerializable]
public sealed class CMUXenoPanelState : EuiStateBase
{
    public int Selected;
    public string Status = "";
    public string Summary = "";
    public string Hive = "";
    public CMUXenoZoneView? Zone;
    public List<string> Castes = new();
    public List<CMUXenoPackLabel> Packs = new();
    public List<CMUSquadMemberView> Members = new();
}

[Serializable, NetSerializable]
public sealed record CMUXenoZoneView(int Map, Vector2 Center, int Radius, string Layout, bool Build, bool Patrol,
    List<Vector2> Sources, List<Vector2> Planned, List<Vector2> Built);
