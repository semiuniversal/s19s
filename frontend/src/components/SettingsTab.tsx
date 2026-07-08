import { useEffect, useState } from 'react'
import {
  Button,
  Group,
  NumberInput,
  Select,
  Stack,
  Text,
  Title,
} from '@mantine/core'
import { modals } from '@mantine/modals'
import { notifications } from '@mantine/notifications'
import { api } from '../api/client'
import type { Settings } from '../api/client'

export function SettingsTab() {
  const [settings, setSettings] = useState<Settings | null>(null)
  const [models, setModels] = useState<string[]>([])
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    api.getSettings().then(setSettings).catch(console.error)
    api
      .getModels()
      .then((res) => setModels(res.data?.map((m) => m.id) ?? []))
      .catch(() => setModels([]))
  }, [])

  const handleSave = async () => {
    if (!settings) return
    setSaving(true)
    try {
      const updated = await api.updateSettings(settings)
      setSettings(updated)
      notifications.show({ message: 'Settings saved', color: 'green' })
    } catch (err) {
      notifications.show({
        message: err instanceof Error ? err.message : 'Failed to save',
        color: 'red',
      })
    } finally {
      setSaving(false)
    }
  }

  const handleClear = () => {
    modals.openConfirmModal({
      title: 'Clear session',
      children: (
        <Text size="sm">
          This will remove all thoughts, edges, and theme counts from the current
          session. This cannot be undone.
        </Text>
      ),
      labels: { confirm: 'Clear', cancel: 'Cancel' },
      confirmProps: { color: 'red' },
      onConfirm: async () => {
        try {
          await api.clearSession()
          notifications.show({ message: 'Session cleared', color: 'green' })
        } catch (err) {
          notifications.show({
            message: err instanceof Error ? err.message : 'Failed to clear',
            color: 'red',
          })
        }
      },
    })
  }

  if (!settings) {
    return <Text c="dimmed">Loading settings...</Text>
  }

  return (
    <Stack gap="md">
      <Title order={3}>Settings</Title>

      <Select
        label="Model"
        description="LiteLLM model for theme extraction and edge labeling"
        data={models.length > 0 ? models : [settings.model]}
        value={settings.model}
        onChange={(value) =>
          value && setSettings({ ...settings, model: value })
        }
        searchable
      />

      <NumberInput
        label="Similarity threshold"
        description="Minimum cosine similarity to consider an edge candidate (0–1)"
        value={settings.similarity_threshold}
        onChange={(value) =>
          setSettings({
            ...settings,
            similarity_threshold: typeof value === 'number' ? value : 0.6,
          })
        }
        min={0}
        max={1}
        step={0.05}
        decimalScale={2}
      />

      <NumberInput
        label="Top-K candidates"
        description="Max number of similar nodes to check per thought"
        value={settings.top_k_candidates}
        onChange={(value) =>
          setSettings({
            ...settings,
            top_k_candidates: typeof value === 'number' ? value : 3,
          })
        }
        min={1}
        max={10}
      />

      <Group>
        <Button onClick={handleSave} loading={saving}>
          Save settings
        </Button>
        <Button color="red" variant="light" onClick={handleClear}>
          Clear session
        </Button>
      </Group>
    </Stack>
  )
}
