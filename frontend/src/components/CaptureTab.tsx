import { useCallback, useEffect, useRef, useState } from 'react'
import {
  Accordion,
  Button,
  Group,
  Kbd,
  Stack,
  Text,
  Textarea,
  Title,
} from '@mantine/core'
import { useHotkeys } from '@mantine/hooks'
import { notifications } from '@mantine/notifications'
import { api } from '../api/client'

const COMMIT_HOTKEY = 'mod+Enter'

export function CaptureTab() {
  const [text, setText] = useState('')
  const [bulkText, setBulkText] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  const focusInput = useCallback(() => {
    requestAnimationFrame(() => textareaRef.current?.focus())
  }, [])

  const handleDone = useCallback(async () => {
    const trimmed = text.trim()
    if (!trimmed || submitting) return
    setSubmitting(true)
    try {
      await api.submitThought(trimmed, 'voice')
      setText('')
      focusInput()
      notifications.show({ message: 'Thought submitted', color: 'green', autoClose: 2000 })
    } catch (err) {
      notifications.show({
        message: err instanceof Error ? err.message : 'Failed to submit',
        color: 'red',
      })
    } finally {
      setSubmitting(false)
    }
  }, [text, submitting, focusInput])

  useHotkeys([[COMMIT_HOTKEY, () => { void handleDone() }]])

  useEffect(() => {
    focusInput()
  }, [focusInput])

  const handleBulkImport = async () => {
    const trimmed = bulkText.trim()
    if (!trimmed) return
    setSubmitting(true)
    try {
      const result = await api.submitBulk(trimmed)
      setBulkText('')
      notifications.show({
        message: `Importing ${result.count} thoughts`,
        color: 'green',
      })
    } catch (err) {
      notifications.show({
        message: err instanceof Error ? err.message : 'Bulk import failed',
        color: 'red',
      })
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Stack gap="md">
      <Title order={3}>Capture</Title>
      <Text size="sm" c="dimmed">
        One thought per box. Use Wispr Flow (or type) with this field focused, then commit
        with <Kbd>Ctrl</Kbd>+<Kbd>Enter</Kbd> — the box clears and you&apos;re ready for the
        next thought.
      </Text>

      <Textarea
        ref={textareaRef}
        placeholder="Focus here, dictate with Wispr Flow, then Ctrl+Enter to commit..."
        value={text}
        onChange={(e) => setText(e.currentTarget.value)}
        onKeyDown={(e) => {
          if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
            e.preventDefault()
            void handleDone()
          }
        }}
        minRows={4}
        autosize
      />

      <Group>
        <Button onClick={() => void handleDone()} loading={submitting} disabled={!text.trim()}>
          Commit thought
        </Button>
        <Text size="sm" c="dimmed">
          <Kbd>Ctrl</Kbd>+<Kbd>Enter</Kbd>
        </Text>
      </Group>

      <Accordion variant="contained">
        <Accordion.Item value="bulk">
          <Accordion.Control>Bulk import</Accordion.Control>
          <Accordion.Panel>
            <Stack gap="sm">
              <Text size="sm" c="dimmed">
                Paste text with one thought per line. Lines are processed sequentially.
              </Text>
              <Textarea
                placeholder="One thought per line..."
                value={bulkText}
                onChange={(e) => setBulkText(e.currentTarget.value)}
                minRows={6}
                autosize
              />
              <Button
                onClick={handleBulkImport}
                loading={submitting}
                disabled={!bulkText.trim()}
              >
                Import
              </Button>
            </Stack>
          </Accordion.Panel>
        </Accordion.Item>
      </Accordion>
    </Stack>
  )
}
