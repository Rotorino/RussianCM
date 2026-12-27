using Content.Client.Administration.Managers;
using Content.Shared.Administration;
using Robust.Client.UserInterface.Controls;

namespace Content.Client.RUMC.CommunityPolls;

public sealed partial class CommunityPollAdminButton : Button
{
    [Dependency] private IClientAdminManager _admins = default!;
    [Dependency] private IEntityManager _entities = default!;

    public CommunityPollAdminButton()
    {
        IoCManager.InjectDependencies(this);
        OnPressed += _ => _entities.System<CommunityPollAdminSystem>().Open();
    }

    protected override void EnteredTree()
    {
        base.EnteredTree();
        _admins.AdminStatusUpdated += Refresh;
        Refresh();
    }

    protected override void ExitedTree()
    {
        _admins.AdminStatusUpdated -= Refresh;
        base.ExitedTree();
    }

    private void Refresh() => Visible = _admins.HasFlag(AdminFlags.Host) || _admins.HasFlag(AdminFlags.Admin);
}
