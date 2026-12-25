// Gene - Dec, 25, 2026: Component tests for FeedbackWidget star selection and submission
import { flushPromises, mount } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'
import FeedbackWidget from '@/components/reader/FeedbackWidget.vue'
import * as api from '@/services/api'

describe('components/reader/FeedbackWidget', () => {
  it('submits selected star rating, optional comment, and screenKey', async () => {
    const spy = vi.spyOn(api, 'apiRequest').mockResolvedValue({ ok: true })
    const wrapper = mount(FeedbackWidget, {
      props: { articleId: 42, screenKey: 'JOBSCHEDULER' }
    })

    // Click the 4th star button
    const starButtons = wrapper.findAll('button')
    await starButtons[3].trigger('click')

    const textarea = wrapper.find('textarea')
    expect(textarea.exists()).toBe(true)
    await textarea.setValue('Clear walkthrough steps')

    const submitBtn = wrapper.findAll('button').find((b) => b.text().includes('Submit Feedback'))
    await submitBtn.trigger('click')
    await flushPromises()

    expect(spy).toHaveBeenCalledWith('/api/v1/articles/42/feedback', {
      method: 'POST',
      body: {
        rating: 4,
        helpful: true,
        comment: 'Clear walkthrough steps',
        screen_key: 'JOBSCHEDULER'
      }
    })
    expect(wrapper.text()).toContain('Thank you for your feedback!')
  })
})
