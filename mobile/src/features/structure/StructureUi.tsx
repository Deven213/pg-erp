import { useState, type ReactNode } from 'react';
import { StyleSheet, View } from 'react-native';
import { Ellipsis, LogIn, Pencil, Trash2 } from 'lucide-react-native';
import { useTranslation } from 'react-i18next';

import { ApiError } from '@/api/errors';
import { useCan } from '@/auth/capabilities';
import { ActionSheet, AppText, ConfirmDialog, IconButton, MessageState, QueryBoundary } from '@/components';
import { usePropertySource } from '@/features/properties/queries';
import { useToast } from '@/providers/ToastProvider';
import { colors, spacing } from '@/theme';
import type { PropertyStructure, StructureKind } from './structureApi';
import { bedCounts } from './structureForms';
import type { Bed } from './structureContract';
import { useDeleteStructure, usePropertyStructure } from './queries';

/** Loading / error / preview handling shared by every structure screen. */
export function StructureBody({ propertyId, children }: { propertyId: string; children: (data: PropertyStructure) => ReactNode }) {
  const { t } = useTranslation();
  const preview = usePropertySource() === 'preview';
  const query = usePropertyStructure(propertyId);
  if (preview) return <MessageState icon={LogIn} title={t('structure.previewTitle')} message={t('structure.previewMessage')} testID="structure-preview" />;
  return (
    <QueryBoundary query={query} errorTitle={t('structure.loadError')}>
      {children}
    </QueryBoundary>
  );
}

export function useStructureRefresh(propertyId: string) {
  const query = usePropertyStructure(propertyId);
  return { refreshing: query.isRefetching, onRefresh: () => void query.refetch() };
}

/** Owner and Manager may change the structure (backend: require_manager). Everyone else only looks. */
export const useCanManageStructure = () => useCan('properties.manage');

/** "2 occupied · 1 vacant · 3 beds" */
export function OccupancyLine({ beds, testID }: { beds: Bed[]; testID?: string }) {
  const { t } = useTranslation();
  const c = bedCounts(beds);
  return (
    <AppText variant="bodySmall" color={colors.ink2} testID={testID}>
      {t('structure.summary', { occupied: c.occupied, vacant: c.vacant, total: c.total })}
    </AppText>
  );
}

/**
 * Header "⋯" button with Edit / Delete for the record a detail screen shows. Delete asks first; the backend
 * refuses records that still have children (409) and the message it sends is shown as is.
 */
export function useRecordMenu(opts: { propertyId: string; kind: StructureKind; id: string; name: string; onEdit: () => void; onDeleted: () => void }) {
  const { t } = useTranslation();
  const toast = useToast();
  const canManage = useCanManageStructure();
  const remove = useDeleteStructure(opts.propertyId);
  const [menu, setMenu] = useState(false);
  const [confirming, setConfirming] = useState(false);

  const confirmDelete = () =>
    remove.mutate(
      { kind: opts.kind, id: opts.id },
      {
        onSuccess: () => {
          setConfirming(false);
          toast.show(t('structure.deleted', { name: opts.name }));
          opts.onDeleted();
        },
        onError: (e) => {
          setConfirming(false);
          toast.show(ApiError.from(e).displayMessage(t), 'error');
        },
      },
    );

  const button = canManage ? (
    <IconButton label={t('structure.more')} onPress={() => setMenu(true)} testID={`${opts.kind}-menu`}>
      <Ellipsis size={20} color={colors.ink} />
    </IconButton>
  ) : undefined;

  const overlays = (
    <>
      <ActionSheet
        visible={menu}
        onClose={() => setMenu(false)}
        title={opts.name}
        items={[
          {
            label: t('structure.edit'),
            icon: Pencil,
            testID: `${opts.kind}-menu-edit`,
            onPress: () => {
              setMenu(false);
              opts.onEdit();
            },
          },
          {
            label: t('structure.delete'),
            icon: Trash2,
            destructive: true,
            testID: `${opts.kind}-menu-delete`,
            onPress: () => {
              setMenu(false);
              setConfirming(true);
            },
          },
        ]}
      />
      <ConfirmDialog
        visible={confirming}
        destructive
        icon={Trash2}
        title={t('structure.deleteTitle', { name: opts.name })}
        message={t('structure.deleteMessage')}
        confirmLabel={t('structure.delete')}
        loading={remove.isPending}
        onConfirm={confirmDelete}
        onCancel={() => setConfirming(false)}
      />
    </>
  );
  return { button, overlays };
}

export function Gap({ children }: { children: ReactNode }) {
  return <View style={styles.gap}>{children}</View>;
}

const styles = StyleSheet.create({ gap: { gap: spacing.md } });
