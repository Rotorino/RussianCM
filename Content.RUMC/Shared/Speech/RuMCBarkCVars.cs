using Robust.Shared.Configuration;

namespace Content.Shared._RuMC14.Speech;

[CVarDefs]
public sealed class RuMCBarkCVars
{
    public static readonly CVarDef<bool> HullrotBarks =
        CVarDef.Create("rumc.hullrot_barks", false, CVar.CLIENT | CVar.REPLICATED | CVar.ARCHIVE);
}
