using Content.Client.CMU14.Round.GunGame;
using Robust.Client.UserInterface.Controls;
using Robust.Shared.ContentPack;

namespace Content.Client.CMU14.Lobby;

public sealed partial class CMUGunGameLobbyPanel
{
    [Dependency] private IResourceManager _resources = default!;
    private readonly CMUGunGameWardrobe.Outfit?[] _outfits = new CMUGunGameWardrobe.Outfit?[CMUGunGameWardrobe.Capacity];
    private CMUGunGameWardrobe _wardrobe = default!;
    private int _editing;
    private bool _confirmDelete;

    private void BuildOutfits()
    {
        _wardrobe = new CMUGunGameWardrobe(_resources.UserData);
        for (var i = 0; i < _outfits.Length; i++)
        {
            var index = i;
            _outfits[i] = _wardrobe.Read(i);
            var row = new BoxContainer { Orientation = BoxContainer.LayoutOrientation.Horizontal, SeparationOverride = 1 };
            var load = new Button { HorizontalExpand = true, ClipText = true, MinHeight = 34, ToggleMode = true };
            var edit = new Button { Text = "...", ToolTip = Loc.GetString("cmu-gun-game-edit-outfit") };
            load.OnPressed += _ => LoadOutfit(index);
            edit.OnPressed += _ => EditOutfit(index);
            row.AddChild(load);
            row.AddChild(edit);
            Saved.AddChild(row);
        }
        OutfitName.IsValid = s => s.Length <= CMUGunGameWardrobe.MaxNameLength;
        OutfitName.OnTextChanged += _ => SaveOutfit.Disabled = !CMUGunGameWardrobe.ValidName(OutfitName.Text);
        OutfitName.OnTextEntered += _ => SaveCurrent();
        SaveOutfit.OnPressed += _ => SaveCurrent();
        CancelEdit.OnPressed += _ => CloseEditor();
        DeleteOutfit.OnPressed += _ =>
        {
            if (_confirmDelete)
                WriteOutfit(null);
            else
            {
                _confirmDelete = true;
                DeleteOutfit.Text = Loc.GetString("cmu-gun-game-confirm-delete");
            }
        };
    }

    private void RefreshOutfits()
    {
        for (var i = 0; i < _outfits.Length; i++)
        {
            var slot = Saved.GetChild(i);
            var load = (Button) slot.GetChild(0);
            var outfit = _outfits[i];
            load.Text = outfit?.Name ?? $"+ {i + 1}";
            load.ToolTip = outfit?.Name ?? Loc.GetString("cmu-gun-game-save-new");
            load.Pressed = outfit?.Look == _look;
            slot.GetChild(1).Visible = outfit != null;
        }
    }

    internal void LoadOutfit(int index)
    {
        if (_outfits[index] is { } outfit)
            UpdateLook(outfit.Look);
        else
            EditOutfit(index);
    }

    private void EditOutfit(int index)
    {
        _editing = index;
        _confirmDelete = false;
        Saved.Visible = false;
        Editor.Visible = true;
        var outfit = _outfits[index];
        DeleteOutfit.Visible = outfit != null;
        DeleteOutfit.Text = Loc.GetString("cmu-gun-game-delete");
        SaveOutfit.Text = Loc.GetString(outfit == null ? "cmu-gun-game-save" : "cmu-gun-game-replace");
        OutfitName.Text = outfit?.Name ?? string.Empty;
        SaveOutfit.Disabled = outfit == null;
        OutfitName.GrabKeyboardFocus();
    }

    private void SaveCurrent()
    {
        var name = OutfitName.Text.Trim();
        if (CMUGunGameWardrobe.ValidName(name))
            WriteOutfit(new CMUGunGameWardrobe.Outfit(name, _look));
    }

    private void WriteOutfit(CMUGunGameWardrobe.Outfit? outfit)
    {
        if (!_wardrobe.Write(_editing, outfit))
        {
            SaveError.Visible = true;
            return;
        }
        _outfits[_editing] = outfit;
        CloseEditor();
    }

    private void CloseEditor()
    {
        SaveError.Visible = false;
        Editor.Visible = false;
        Saved.Visible = true;
        RefreshOutfits();
    }
}
