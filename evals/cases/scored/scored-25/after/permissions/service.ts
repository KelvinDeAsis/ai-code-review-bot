import {
  canAssignRole,
  canManageFolder,
  hasRoleAtLeast,
  type Actor,
  type Folder,
  type Role,
} from "./checks";

export interface FolderStore {
  // Run change and persist its result atomically for this folder.
  updateFolder(folderId: string, change: (folder: Folder | null) => Folder): Promise<Folder>;
}

export class FolderPermissionService {
  constructor(private readonly store: FolderStore) {}

  async updateMemberRole(
    actor: Actor,
    folderId: string,
    targetUserId: string,
    newRole: Role
  ): Promise<Folder> {
    return this.store.updateFolder(folderId, (folder) => {
      if (!folder || !canManageFolder(actor, folder)) {
        throw new Error("Folder not found");
      }
      if (
        !canAssignRole(actor, newRole) ||
        (Object.hasOwn(folder.members, targetUserId) &&
          !canAssignRole(actor, folder.members[targetUserId]))
      ) {
        throw new Error("Forbidden");
      }
      return { ...folder, members: { ...folder.members, [targetUserId]: newRole } };
    });
  }

  async revokeMember(
    actor: Actor,
    folderId: string,
    targetUserId: string
  ): Promise<Folder> {
    if (!hasRoleAtLeast(actor, "admin")) {
      throw new Error("Forbidden");
    }
    return this.store.updateFolder(folderId, (folder) => {
      if (!folder) {
        throw new Error("Folder not found");
      }
      if (
        Object.hasOwn(folder.members, targetUserId) &&
        !canAssignRole(actor, folder.members[targetUserId])
      ) {
        throw new Error("Forbidden");
      }
      const nextMembers = { ...folder.members };
      delete nextMembers[targetUserId];
      return { ...folder, members: nextMembers };
    });
  }
}
