using System.Linq;
using Content.Client.Administration.Managers;
using Content.Client.CMU14.Lobby;
using Content.Shared.Administration;
using Content.Shared.CMU14.Lobby;
using Robust.Client.GameObjects;
using Robust.Shared.Prototypes;

namespace Content.Client.CMU14.Expeditions;

public sealed partial class CMUSquadPanelEui
{
    [Dependency] private IClientAdminManager _admins = default!;
    [Dependency] private IPrototypeManager _prototypes = default!;
    [Dependency] private IEntityManager _entities = default!;

    private CMUOperationKitWindow? _kit;
    private string[]? _itemIds;
    private string _squadKit = "";
    private readonly List<string?> _memberKits = new();

    private List<string> SpawnKits(int count, bool custom)
    {
        if (_squadKit.Length == 0 && (!custom || _memberKits.All(kit => kit == null)))
            return new();
        return custom ? _memberKits.Select(kit => kit ?? _squadKit).ToList() : Enumerable.Repeat(_squadKit, count).ToList();
    }

    private void SetupKits(CMUSquadPanelWindow w)
    {
        w.Equipment.Visible = _admins.HasFlag(AdminFlags.Spawn);
        w.KitTarget.OnItemSelected += args =>
        {
            _kit?.Close();
            w.KitTarget.SelectId(args.Id);
            PreviewKit(w);
        };
        w.ResetKit.OnPressed += _ =>
        {
            _kit?.Close();
            SetKit(w, null);
        };
        w.EditKit.OnPressed += _ =>
        {
            if (_kit != null)
            {
                _kit.MoveToFront();
                return;
            }
            var factory = _entities.ComponentFactory;
            _itemIds ??= _prototypes.EnumeratePrototypes<EntityPrototype>()
                .Where(item => CMUOperationKit.IsItem(item, factory)).Select(item => item.ID).Order().ToArray();
            _kit = new CMUOperationKitWindow();
            _kit.Setup(TargetLabel(w.KitTarget.SelectedId), null, SelectedKit(w), _itemIds,
                _entities.System<SpriteSystem>(), _prototypes, factory, edits => SetKit(w, edits), squad: true);
            _kit.OnClose += () => _kit = null;
            _kit.OpenCentered();
        };
    }

    private string TargetLabel(int id) => id == 0 ? Loc.GetString("cmu-ai-kit-all") :
        $"{id}. {RoleLabel(_composition[id - 1])}" + (_memberKits[id - 1] != null ? "  *" : "");

    private string SelectedKit(CMUSquadPanelWindow w) =>
        w.KitTarget.SelectedId > 0 ? _memberKits[w.KitTarget.SelectedId - 1] ?? _squadKit : _squadKit;

    private void SetKit(CMUSquadPanelWindow w, string? edits)
    {
        var id = w.KitTarget.SelectedId;
        if (id == 0)
            _squadKit = edits ?? "";
        else
            _memberKits[id - 1] = edits;
        RefreshKitTargets(w, id);
    }

    private void RefreshKitTargets(CMUSquadPanelWindow w, int selected = 0)
    {
        if (selected == 0)
            _kit?.Close();
        w.KitTarget.Clear();
        for (var i = 0; i <= (w.Custom.Pressed ? _composition.Count : 0); i++)
            w.KitTarget.AddItem(TargetLabel(i), i);
        w.KitTarget.SelectId(selected);
        PreviewKit(w);
    }

    private void PreviewKit(CMUSquadPanelWindow w)
    {
        var edits = SelectedKit(w);
        var member = w.KitTarget.SelectedId - 1;
        w.ResetKit.Disabled = member < 0 ? _squadKit.Length == 0 : _memberKits[member] == null;
        w.EditKit.Text = Loc.GetString("cmu-kit-edit", ("count", edits.Split(',', StringSplitOptions.RemoveEmptyEntries).Length));
        w.KitHint.SetMessage(Loc.GetString(w.Custom.Pressed ? "cmu-ai-kit-individual" : "cmu-ai-kit-help"));
        CMUKitIcons.Fill(w.KitIcons, CMUOperationKit.Icons(CMUOperationKit.Apply(null, edits), edits).Take(8),
            _entities.System<SpriteSystem>(), _prototypes);
    }
}
