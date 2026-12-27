# English Hierarchy Names, Chinese Display Labels, and Zero-Quota Default Icons

Keep editable Hierarchy menu GameObjects in clean ASCII PascalCase while writing Chinese display text to `ModularAvatarMenuItem.label`, `Control.name`, and `MenuFolder.menuName`, and default missing icon generation to zero-quota 3D black-white differential renders or PowerShell vector silhouettes rather than AI image generation. Renaming Hierarchy nodes with `/` or touching frozen functional nodes breaks AnimationClip and MA `referencePath` bindings, while AI generation burns quota and introduces white halos unless specifically requested for illustrated Q-style icons.

## Consequences

- Every menu edit runs `scan_menu_items.cs` first to classify Frozen Nodes before renaming.
- Illustrated AI icons are explicitly delegated to the user-invoked `/vrc-ai-image-generation` skill.
