using System.Linq;
using Content.Shared.CMU14.Expeditions;
using Content.Client.CMU14.Lobby;
using Content.Shared.CMU14.Lobby;
using Robust.Client.UserInterface.Controls;
using Robust.Client.UserInterface.CustomControls;
using Robust.Shared.ContentPack;

namespace Content.Client.CMU14.Expeditions;

public sealed partial class CMUSquadPanelEui
{
    [Dependency] private IResourceManager _resources = default!;
    private DefaultWindow? _presets;

    private void OpenPresets()
    {
        if (!_optionsLoaded || _window is not { } w)
            return;
        if (_presets != null)
        {
            _presets.MoveToFront();
            return;
        }

        var data = _resources.UserData;
        var window = _presets = new DefaultWindow { Title = Loc.GetString("cmu-ai-presets"), MinSize = new(472, 410) };
        window.OnClose += () => _presets = null;
        var name = new LineEdit { HorizontalExpand = true, PlaceHolder = Loc.GetString("cmu-ai-name") };
        var save = new CMUActionButton { Text = Loc.GetString("cmu-ai-save"), Primary = true };
        var list = new ItemList { VerticalExpand = true };
        var load = new CMUActionButton { Text = Loc.GetString("cmu-ai-load"), HorizontalExpand = true, Primary = true };
        var delete = new CMUActionButton { Text = Loc.GetString("cmu-ai-delete") };
        var hint = new RichTextLabel { MaxWidth = 420 };
        var column = new BoxContainer { Orientation = BoxContainer.LayoutOrientation.Vertical, Margin = new Thickness(12), SeparationOverride = 8 };
        window.Contents.AddChild(column);
        column.AddChild(new RichTextLabel { Text = Loc.GetString("cmu-ai-presets-help"), MaxWidth = 420 });
        column.AddChild(new BoxContainer { SeparationOverride = 5, Children = { name, save } });
        column.AddChild(list);
        column.AddChild(hint);
        column.AddChild(new BoxContainer { SeparationOverride = 5, Children = { load, delete } });

        var slots = new CMUSquadPreset?[CMUSquadPreset.Capacity];
        var selected = -1;
        void Reset(string status)
        {
            list.Clear();
            selected = -1;
            load.Disabled = delete.Disabled = true;
            delete.Text = Loc.GetString("cmu-ai-delete");
            name.Text = "";
            hint.SetMessage(Loc.GetString(status));
            for (var i = 0; i < slots.Length; i++)
            {
                slots[i] = CMUSquadPreset.Read(data, i);
                if (slots[i] is { } item)
                    list.AddItem($"{item.Name}  ·  {item.Count} × {OutfitLabel(item.Outfit)}").Metadata = i;
            }
        }

        bool KitOk(string? edits) => edits == null || CMUOperationKit.Valid(edits, _prototypes, _entities.ComponentFactory);
        list.OnItemSelected += e =>
        {
            if (list[e.ItemIndex].Metadata is not int index || slots[index] is not { } item)
                return;
            selected = index;
            name.Text = item.Name;
            delete.Disabled = false;
            delete.Text = Loc.GetString("cmu-ai-delete");
            load.Disabled = !_variants.Contains(item.Variant) || !_outfits.Contains(item.Outfit) ||
                !CMUSquadNames.Units.Contains(item.NameUnit) || !_doctrines.Contains(item.Doctrine) || !item.Roles.All(_state.Roles.Contains) ||
                !KitOk(item.SquadKit) || !item.Kits.All(KitOk);
            hint.SetMessage(load.Disabled ? Loc.GetString("cmu-ai-missing") :
                $"{BehaviorLabel(item.Doctrine)}  ·  " + (item.Roles.Count == 0 ? RoleLabel(item.Variant) :
                string.Join(", ", item.Roles.GroupBy(r => r).Select(g => $"{g.Count()} × {RoleLabel(g.Key)}"))));
        };
        name.OnTextChanged += _ => save.Text = Loc.GetString(Find() < 0 ? "cmu-ai-save" : "cmu-ai-replace");
        int Find() => Array.FindIndex(slots, p => p != null && p.Name.Equals(name.Text.Trim(), StringComparison.OrdinalIgnoreCase));
        save.OnPressed += _ =>
        {
            var title = name.Text.Trim();
            var count = w.Custom.Pressed ? _composition.Count : int.TryParse(w.Count.Text, out var n) ? n : 0;
            if (!CMUSquadPreset.ValidName(title) || count is < 1 or > 12)
            {
                hint.SetMessage(Loc.GetString("cmu-ai-bad-preset"));
                return;
            }
            var index = Find();
            if (index < 0)
                index = Array.IndexOf(slots, null);
            var item = new CMUSquadPreset(title, count, _variants[w.Variant.SelectedId], _outfits[w.Outfit.SelectedId],
                _doctrines[w.Doctrine.SelectedId], _squadKit, w.Custom.Pressed ? _composition : new(),
                w.Custom.Pressed ? _memberKits : new(), CMUSquadNames.Units[w.NameUnit.SelectedId]);
            if (!CMUSquadPreset.Write(data, index, item))
                hint.SetMessage(Loc.GetString("cmu-ai-save-error"));
            else
                Reset("cmu-ai-saved");
        };
        delete.OnPressed += _ =>
        {
            if (delete.Text != Loc.GetString("cmu-ai-confirm"))
            {
                delete.Text = Loc.GetString("cmu-ai-confirm");
                return;
            }
            if (CMUSquadPreset.Write(data, selected, null))
                Reset("cmu-ai-deleted");
            else
                hint.SetMessage(Loc.GetString("cmu-ai-save-error"));
        };
        load.OnPressed += _ =>
        {
            if (selected < 0 || slots[selected] is not { } item)
                return;
            _kit?.Close();
            w.Variant.SelectId(Array.IndexOf(_variants, item.Variant));
            w.Outfit.SelectId(Array.IndexOf(_outfits, item.Outfit));
            w.NameUnit.SelectId(Array.IndexOf(CMUSquadNames.Units, item.NameUnit));
            w.Doctrine.SelectId(Array.IndexOf(_doctrines, item.Doctrine));
            w.Count.Text = item.Count.ToString();
            _squadKit = item.SquadKit;
            _composition.Clear();
            _composition.AddRange(item.Roles);
            _memberKits.Clear();
            _memberKits.AddRange(item.Kits);
            w.Custom.Pressed = item.Roles.Count > 0;
            RefreshComposition();
            DescribeDoctrine();
            window.Close();
        };
        Reset("cmu-ai-preset-hint");
        window.OpenCentered();
    }
}
