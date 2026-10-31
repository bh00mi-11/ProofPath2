/** Evidence Passport and Provenance Ladder. Data is loaded from the owner's backend case. */
import React, { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, Platform, Pressable, ScrollView, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import * as FileSystem from 'expo-file-system/legacy';
import * as Sharing from 'expo-sharing';
import { ThemedView } from '@/components/themed-view';
import { ThemedText } from '@/components/themed-text';
import { useCaseState } from '@/context/CaseContext';
import { apiCaseService } from '@/services/api-case-service';
import { BrandColors, Colors } from '@/constants/theme';
import type { EvidencePassport, PassportVerification } from '@/types/proofpath.types';

export default function PassportScreen() {
  const { currentCase } = useCaseState();
  const [passport, setPassport] = useState<EvidencePassport | null>(null);
  const [verification, setVerification] = useState<PassportVerification | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const caseId = currentCase?.id;

  const refresh = useCallback(async () => {
    if (!caseId) return;
    setBusy(true);
    setError('');
    try {
      setPassport(await apiCaseService.getEvidencePassport(caseId));
      setVerification(null);
    } catch (err: any) {
      setError(err.message || 'Could not load evidence passport');
    } finally {
      setBusy(false);
    }
  }, [caseId]);

  useEffect(() => { void refresh(); }, [refresh]);

  const verify = async () => {
    if (!caseId || !passport) return;
    setBusy(true);
    setError('');
    try {
      const result = await apiCaseService.verifyEvidencePassport(caseId, passport.evidence);
      setVerification(result);
      setNotice(result.passed ? 'All saved manifest entries match the current vault.' : 'Verification found missing, changed or unlisted evidence. Review results below.');
    } catch (err: any) {
      setError(err.message || 'Integrity verification failed');
    } finally {
      setBusy(false);
    }
  };

  const review = async (observationId: string) => {
    if (!caseId) return;
    setBusy(true);
    setError('');
    try {
      await apiCaseService.reviewObservation(caseId, observationId);
      setPassport(await apiCaseService.getEvidencePassport(caseId));
      setNotice('Review recorded. This means you inspected the observation, not that its claim was externally verified.');
    } catch (err: any) {
      setError(err.message || 'Could not record review');
    } finally {
      setBusy(false);
    }
  };

  const exportManifest = async () => {
    if (!passport || !caseId) return;
    setBusy(true);
    setError('');
    try {
      const fileName = `ProofPATH_Evidence_Passport_${caseId.replace(/[^a-zA-Z0-9_-]/g, '_')}.json`;
      const serialized = JSON.stringify(passport, null, 2);
      if (Platform.OS === 'web') {
        const blob = new Blob([serialized], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const anchor = document.createElement('a');
        anchor.href = url;
        anchor.download = fileName;
        document.body.appendChild(anchor);
        anchor.click();
        anchor.remove();
        setTimeout(() => URL.revokeObjectURL(url), 5000);
      } else {
        const root = FileSystem.documentDirectory || FileSystem.cacheDirectory;
        if (!root) throw new Error('Device document storage is not available');
        const uri = `${root}${fileName}`;
        await FileSystem.writeAsStringAsync(uri, serialized, { encoding: FileSystem.EncodingType.UTF8 });
        if (await Sharing.isAvailableAsync()) {
          await Sharing.shareAsync(uri, { mimeType: 'application/json', dialogTitle: 'Share evidence manifest (sensitive)' });
        } else {
          setNotice(`Manifest saved locally: ${fileName}. Sharing is unavailable on this device.`);
        }
      }
      setNotice('Manifest generated. It contains sensitive metadata but NO raw evidence files. Review before sharing.');
    } catch (err: any) {
      setError(err.message || 'Could not save evidence manifest');
    } finally {
      setBusy(false);
    }
  };

  return (
    <ThemedView style={styles.root}>
      <SafeAreaView style={styles.safe}>
        <ScrollView contentContainerStyle={styles.body}>
          <View style={styles.header}>
            <ThemedText style={styles.eyebrow}>PROOFPATH / EVIDENCE INTEGRITY</ThemedText>
            <ThemedText type="title">Evidence Passport</ThemedText>
            <ThemedText style={styles.subtitle}>Review provenance, verify the saved files against their SHA-256 digests, and export a manifest without exposing original attachments.</ThemedText>
            <View style={styles.rule}>
              <ThemedText style={styles.ruleText}>A matching hash proves the stored bytes have not changed. It does not prove the incident happened, the file is authentic, or that a court will accept it.</ThemedText>
            </View>
          </View>
          {!caseId ? <View style={styles.card}><ThemedText>Create or choose an incident record first.</ThemedText></View> : null}
          {!!error && <View style={styles.error}><ThemedText style={styles.errorText}>{error}</ThemedText></View>}
          {!!notice && <View style={styles.notice}><ThemedText style={styles.noticeText}>{notice}</ThemedText></View>}
          {busy ? <ActivityIndicator color={BrandColors.indigo} size="large" /> : null}
          {passport && (
            <>
              <View style={styles.summary}>
                <View style={styles.stat}><ThemedText style={styles.statValue}>{passport.integrity_summary.total}</ThemedText><ThemedText style={styles.statLabel}>Artifacts</ThemedText></View>
                <View style={styles.stat}><ThemedText style={styles.statValue}>{passport.integrity_summary.matching}</ThemedText><ThemedText style={styles.statLabel}>Intact</ThemedText></View>
                <View style={styles.stat}><ThemedText style={styles.statValue}>{passport.integrity_summary.requires_attention}</ThemedText><ThemedText style={styles.statLabel}>Review</ThemedText></View>
              </View>
              <View style={styles.actions}>
                <Pressable accessibilityRole="button" disabled={busy} style={styles.primary} onPress={verify}><ThemedText style={styles.primaryText}>Verify stored evidence</ThemedText></Pressable>
                <Pressable accessibilityRole="button" disabled={busy} style={styles.secondary} onPress={exportManifest}><ThemedText style={styles.secondaryText}>Export passport JSON</ThemedText></Pressable>
                <Pressable accessibilityRole="button" disabled={busy} style={styles.secondary} onPress={() => void refresh()}><ThemedText style={styles.secondaryText}>Refresh</ThemedText></Pressable>
              </View>
              {verification && (
                <View style={styles.card}>
                  <ThemedText type="subtitle">Verification {verification.passed ? 'passed' : 'needs attention'}</ThemedText>
                  <ThemedText style={styles.minor}>Checked {verification.checked} entries. {verification.missing_from_manifest.length} not present in saved manifest.</ThemedText>
                  {verification.results.map(row => <ThemedText key={`${row.id}-${row.status}`} style={styles.minor}>{row.id}: {row.status}</ThemedText>)}
                </View>
              )}
              <View style={styles.section}>
                <ThemedText type="subtitle">Saved file integrity</ThemedText>
                {passport.evidence.length === 0 ? <ThemedText>No evidence uploaded yet.</ThemedText> : passport.evidence.map(item => (
                  <View key={item.id} style={styles.card}>
                    <View style={styles.cardTop}><ThemedText style={styles.filename}>{item.filename}</ThemedText><ThemedText style={[styles.tag, item.integrity !== 'MATCH' && styles.problemTag]}>{item.integrity}</ThemedText></View>
                    <ThemedText style={styles.minor}>SHA-256 · {item.sha256}</ThemedText>
                    <ThemedText style={styles.minor}>{item.file_size} bytes · Ingested {item.ingested_at}</ThemedText>
                  </View>
                ))}
              </View>
              <View style={styles.section}>
                <ThemedText type="subtitle">Provenance Ladder</ThemedText>
                <ThemedText style={styles.subtitle}>Source labels are conservative. A user review can move an observation to USER_REVIEWED, but external confirmation is never claimed automatically.</ThemedText>
                {passport.observations.length === 0 ? <ThemedText>No observations recorded yet.</ThemedText> : passport.observations.map(obs => (
                  <View key={obs.id} style={styles.card}>
                    <View style={styles.cardTop}><ThemedText style={styles.filename}>{obs.field}</ThemedText><ThemedText style={styles.tag}>{obs.provenance_level.replace(/_/g, ' ')}</ThemedText></View>
                    <ThemedText style={styles.minor}>Source: {obs.source_type} · {obs.artifact_id || 'No attached file'}</ThemedText>
                    {!obs.reviewed && <Pressable accessibilityRole="button" disabled={busy} style={styles.reviewAction} onPress={() => review(obs.id)}><ThemedText style={styles.reviewText}>I have reviewed this observation</ThemedText></Pressable>}
                  </View>
                ))}
              </View>
              <View style={styles.section}>
                <ThemedText type="subtitle">Disclosure generation history</ThemedText>
                <ThemedText style={styles.subtitle}>Records when a PDF was generated, not whether it was sent, opened, or received.</ThemedText>
                {passport.disclosure_generations.length === 0 ? <ThemedText style={styles.minor}>No report generated yet.</ThemedText> : passport.disclosure_generations.map(row => <View key={row.id} style={styles.card}><ThemedText style={styles.filename}>{row.recipient_type.replace(/_/g, ' ')}</ThemedText><ThemedText style={styles.minor}>{row.generated_at} · PDF SHA-256: {row.pdf_sha256}</ThemedText></View>)}
              </View>
            </>
          )}
        </ScrollView>
      </SafeAreaView>
    </ThemedView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: Colors.light.background }, safe: { flex: 1 },
  body: { width: '100%', maxWidth: 930, alignSelf: 'center', padding: 22, paddingBottom: 80, gap: 18 },
  header: { gap: 12, paddingVertical: 16 }, eyebrow: { color: BrandColors.indigo, fontSize: 11, fontWeight: '800', letterSpacing: 1.8 },
  subtitle: { color: Colors.light.textSecondary, fontSize: 14, lineHeight: 22 },
  rule: { backgroundColor: BrandColors.indigoLight, borderRadius: 12, padding: 14, borderLeftWidth: 3, borderLeftColor: BrandColors.indigo },
  ruleText: { color: Colors.light.text, fontSize: 13, lineHeight: 20 },
  summary: { flexDirection: 'row', gap: 10, flexWrap: 'wrap' }, stat: { flex: 1, minWidth: 120, backgroundColor: '#fff', padding: 18, borderRadius: 14, borderWidth: 1, borderColor: Colors.light.border },
  statValue: { fontSize: 29, fontWeight: '800', color: BrandColors.indigo }, statLabel: { color: Colors.light.textSecondary, marginTop: 2 },
  actions: { flexDirection: 'row', gap: 10, flexWrap: 'wrap' },
  primary: { paddingVertical: 12, paddingHorizontal: 16, backgroundColor: BrandColors.indigo, borderRadius: 10 },
  primaryText: { color: '#fff', fontWeight: '700' },
  secondary: { paddingVertical: 12, paddingHorizontal: 16, backgroundColor: '#fff', borderWidth: 1, borderColor: BrandColors.indigoBorder, borderRadius: 10 },
  secondaryText: { color: BrandColors.indigo, fontWeight: '700' },
  section: { gap: 10, marginTop: 8 }, card: { padding: 15, backgroundColor: '#fff', borderRadius: 12, borderColor: Colors.light.border, borderWidth: 1, gap: 8 },
  cardTop: { flexDirection: 'row', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 },
  filename: { color: Colors.light.text, fontWeight: '700', fontSize: 14, flexShrink: 1 }, minor: { color: Colors.light.textSecondary, fontSize: 12, lineHeight: 19 },
  tag: { alignSelf: 'flex-start', paddingHorizontal: 8, paddingVertical: 4, borderRadius: 5, backgroundColor: BrandColors.successLight, color: '#065F46', fontSize: 11, fontWeight: '700' },
  problemTag: { backgroundColor: BrandColors.dangerLight, color: BrandColors.danger },
  reviewAction: { alignSelf: 'flex-start', paddingVertical: 9, paddingHorizontal: 12, backgroundColor: BrandColors.indigoLight, borderRadius: 8 },
  reviewText: { color: BrandColors.indigo, fontWeight: '700', fontSize: 12 },
  notice: { padding: 12, borderRadius: 9, backgroundColor: '#ECFDF5' }, noticeText: { color: '#065F46', lineHeight: 20 },
  error: { padding: 12, borderRadius: 9, backgroundColor: '#FEF2F2' }, errorText: { color: BrandColors.danger },
});
