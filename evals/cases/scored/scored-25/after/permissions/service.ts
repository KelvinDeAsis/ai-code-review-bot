import {
  Actor,
  canAssignRole,
  canManageFolder,
  Folder,
  hasRoleAtLeast,
  Role,
} from "./checks";

export interface FolderStore {
  getFolder(folderId: string): Promise<Folder | null>;
  saveFolder(folder: Folder): Promise<void>;
}

export class FolderPermissionService {
  constructor(private readonly store: FolderStore) {}

  async updateMemberRole(
    actor: Actor,
    folderId: string,
    targetUserId: string,
    newRole: Role
  ): Promise<Folder> {
    const folder = await this.store.getFolder(folderId);
    if (!folder) {
      throw new Error("Folder not found");
    }
    if (!canManageFolder(actor, folder) || !canAssignRole(actor, newRole)) {
      throw new Error("Forbidden");
    }
    const updated: Folder = {
      ...folder,
      members: { ...folder.members, [targetUserId]: newRole },
    };
    await this.store.saveFolder(updated);
    return updated;
  }

  async revokeMember(
    actor: Actor,
    folderId: string,
    targetUserId: string
  ): Promise<Folder> {
    const folder = await this.store.getFolder(folderId);
    if (!folder) {
      throw new Error("Folder not found");
    }
    if (!hasRoleAtLeast(actor, "admin")) {
      throw new Error("Forbidden");
    }
    const nextMembers = { ...folder.members };
    delete nextMembers[targetUserId];
    const updated: Folder = { ...folder, members: nextMembers };
    await this.store.saveFolder(updated);
    return updated;
  }
}
