// ReSharper disable CheckNamespace

using Robust.Shared.Configuration;

namespace Content.Shared.CCVar;

public sealed partial class CCVars
{
    // Set either limit to zero to keep mini replays only for the current round.
    public static readonly CVarDef<int> CMUReplayRetentionDays =
        CVarDef.Create("cmu.replay_retention_days", 30, CVar.SERVERONLY | CVar.ARCHIVE);

    public static readonly CVarDef<int> CMUReplayArchiveGB =
        CVarDef.Create("cmu.replay_archive_gb", 30, CVar.SERVERONLY | CVar.ARCHIVE);

    // Server operators can replace this comma-separated list without a content update.
    public static readonly CVarDef<string> CMUAdminAlertWords = CVarDef.Create("cmu.admin_alert_words",
        "nigger,nigga,faggot,kike,chink,spic,tranny,raghead,wetback,gook,retard,kill yourself",
        CVar.SERVERONLY | CVar.ARCHIVE);

    /// <summary>
    /// When an admin claims or acknowledges an AHelp ticket, tell the player that admin's name.
    /// Stealthed admins are never named. Off: the player only hears that an admin is handling the ticket.
    /// </summary>
    public static readonly CVarDef<bool> CMUAhelpTicketShowClaimer =
        CVarDef.Create("cmu.ahelp_ticket_show_claimer", true, CVar.SERVERONLY | CVar.ARCHIVE);
}
