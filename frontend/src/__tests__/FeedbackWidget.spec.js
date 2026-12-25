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

  it('shows quick-reason chips for low ratings and surfaces retryable errors on failure', async () => {
    const spy = vi.spyOn(api, 'apiRequest').mockRejectedValueOnce(new Error('Rate limit reached')).mockResolvedValueOnce({ ok: true })
    const wrapper = mount(FeedbackWidget, {
      props: { articleId: 99 }
    })

    // Click 2nd star -> quick-reason chips appear
    const stars = wrapper.findAll('button')
    await stars[1].trigger('click')
    expect(wrapper.text()).toContain('Outdated screenshots')

    const reasonBtn = wrapper.findAll('button').find((b) => b.text() === 'Missing steps')
    await reasonBtn.trigger('click')
    await wrapper.find('textarea').setValue('Need step 4')

    // First submit fails cleanly with inline alert + Retry label
    const submitBtn = wrapper.findAll('button').find((b) => b.text().includes('Submit Feedback'))
    await submitBtn.trigger('click')
    await flushPromises()
    expect(wrapper.find('[role="alert"]').text()).toContain('Rate limit reached')
    expect(wrapper.text()).toContain('Retry Feedback')

    // Retry succeeds and prepends selected reason tag
    const retryBtn = wrapper.findAll('button').find((b) => b.text().includes('Retry Feedback'))
    await retryBtn.trigger('click')
    await flushPromises()
    expect(spy).toHaveBeenLastCalledWith('/api/v1/articles/99/feedback', {
      method: 'POST',
      body: {
        rating: 2,
        helpful: false,
        comment: '[Missing steps] Need step 4',
        screen_key: ''
      }
    })
    expect(wrapper.text()).toContain('Thank you for your feedback!')
  })
})
