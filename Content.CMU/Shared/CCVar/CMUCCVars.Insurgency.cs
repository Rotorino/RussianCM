using Robust.Shared.Configuration;

namespace Content.Shared.CCVar;

public sealed partial class CCVars
{
    /// <summary>Active xenos per Insurgency hive before new bursts are banked. Zero disables the limit.</summary>
    public static readonly CVarDef<int> CMUInsurgencyXenoLimit =
        CVarDef.Create("cmu.insurgency_xeno_limit", 7, CVar.SERVERONLY | CVar.ARCHIVE);
}
