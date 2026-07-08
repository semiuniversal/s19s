import { useCallback, useState } from 'react'
import {
  Accordion,
  Button,
  Group,
  Stack,
  Text,
  Textarea,
  Title,
} from '@mantine/core'
import { notifications } from '@mantine/notifications'
import { IconMicrophone, IconMicrophoneOff } from '@tabler/icons-react'
import { api } from '../api/client'
import { useSpeechRecognition } from '../hooks/useSpeechRecognition'

export function CaptureTab() {
  const [text, setText] = useState('')
  const [bulkText, setBulkText] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const handleTranscript = useCallback((transcript: string, isFinal: boolean) => {
    if (isFinal) {
      setText((prev) => (prev ? `${prev} ${transcript}` : transcript).trim())
    }
  }, [])

  const { supported, listening, start, stop } = useSpeechRecognition(handleTranscript)

  const handleDone = async () => {
    const trimmed = text.trim()
    if (!trimmed) return
    setSubmitting(true)
    try {
      await api.submitThought(trimmed, 'voice')
      setText('')
      notifications.show({ message: 'Thought submitted', color: 'green' })
    } catch (err) {
      notifications.show({
        message: err instanceof Error ? err.message : 'Failed to submit',
        color: 'red',
      })
    } finally {
      setSubmitting(false)
    }
  }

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
        Speak or type a thought, then hit Done to commit it. The mic keeps listening
        for the next one.
      </Text>

      {!supported && (
        <Text size="sm" c="orange">
          Voice input requires Chrome (Web Speech API). You can still type thoughts.
        </Text>
      )}

      <Textarea
        placeholder="Your thought..."
        value={text}
        onChange={(e) => setText(e.currentTarget.value)}
        minRows={4}
        autosize
      />

      <Group>
        <Button onClick={handleDone} loading={submitting} disabled={!text.trim()}>
          Done
        </Button>
        {supported && (
          <Button
            variant="light"
            leftSection={listening ? <IconMicrophoneOff size={16} /> : <IconMicrophone size={16} />}
            onClick={listening ? stop : start}
          >
            {listening ? 'Stop mic' : 'Start mic'}
          </Button>
        )}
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
