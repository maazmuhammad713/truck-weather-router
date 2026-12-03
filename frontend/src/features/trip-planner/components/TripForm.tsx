import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { Controller, useForm } from 'react-hook-form'

import { Button } from '@/components/ui/Button'
import { Field } from '@/components/ui/Field'
import { describedBy } from '@/components/ui/field-ids'
import { Input } from '@/components/ui/Input'
import { SegmentedControl } from '@/components/ui/SegmentedControl'
import type { TripPlanRequest } from '@/types/api'

import {
  CHECKPOINT_INTERVALS,
  createTripFormSchema,
  defaultTripFormValues,
  formFieldForError,
  MAX_LOAD_LBS,
  type TripFormInput,
  type TripFormValues,
  toTripPlanRequest,
} from '../schemas/trip-form.schema'
import { PlaceAutocomplete } from './PlaceAutocomplete'
import styles from './TripForm.module.css'

const INTERVAL_OPTIONS = CHECKPOINT_INTERVALS.map((miles) => ({
  value: miles,
  label: `${miles} mi`,
}))

type TripFormProps = {
  onPlan: (request: TripPlanRequest) => Promise<unknown>
  isPlanning: boolean
  now?: () => Date
}

export function TripForm({ onPlan, isPlanning, now = () => new Date() }: TripFormProps) {
  // Built once per mount; the schema keeps `now` to judge the departure time at submit.
  const [schema] = useState(() => createTripFormSchema(now))
  const [defaultValues] = useState(() => defaultTripFormValues(now()))

  const {
    control,
    register,
    handleSubmit,
    getValues,
    setValue,
    setError,
    formState: { errors },
  } = useForm<TripFormInput, unknown, TripFormValues>({
    resolver: zodResolver(schema),
    defaultValues,
  })

  const submit = handleSubmit(async (values) => {
    try {
      await onPlan(toTripPlanRequest(values))
    } catch (error) {
      // Errors about one input belong next to it; the rest are shown with the results.
      const formField = formFieldForError(error)
      if (formField && error instanceof Error) {
        setError(formField, { message: error.message }, { shouldFocus: true })
      }
    }
  })

  function swapPlaces() {
    const { origin, destination } = getValues()
    setValue('origin', destination)
    setValue('destination', origin)
  }

  return (
    <form className={styles.form} onSubmit={submit} noValidate aria-label="Trip details">
      <div className={styles.places}>
        <Controller
          control={control}
          name="origin"
          render={({ field, fieldState }) => (
            <Field label="From" htmlFor="origin" error={fieldState.error?.message}>
              <PlaceAutocomplete
                id="origin"
                placeholder="City or address"
                value={field.value}
                onChange={field.onChange}
                onBlur={field.onBlur}
                inputRef={field.ref}
                error={fieldState.error?.message}
              />
            </Field>
          )}
        />
        <Button
          variant="ghost"
          size="sm"
          className={styles.swap}
          onClick={swapPlaces}
          aria-label="Swap origin and destination"
          title="Swap origin and destination"
        >
          ⇅
        </Button>
        <Controller
          control={control}
          name="destination"
          render={({ field, fieldState }) => (
            <Field label="To" htmlFor="destination" error={fieldState.error?.message}>
              <PlaceAutocomplete
                id="destination"
                placeholder="City or address"
                value={field.value}
                onChange={field.onChange}
                onBlur={field.onBlur}
                inputRef={field.ref}
                error={fieldState.error?.message}
              />
            </Field>
          )}
        />
      </div>

      <div className={styles.row}>
        <Field
          label="Departure"
          htmlFor="departure"
          error={errors.departure?.message}
          hint="Your local time"
        >
          <Input
            id="departure"
            type="datetime-local"
            invalid={Boolean(errors.departure)}
            aria-describedby={describedBy('departure', {
              error: errors.departure?.message,
              hint: 'Your local time',
            })}
            {...register('departure')}
          />
        </Field>
        <Field label="Load (lb)" htmlFor="load" error={errors.load?.message}>
          <Input
            id="load"
            type="number"
            inputMode="numeric"
            min={1}
            max={MAX_LOAD_LBS}
            step={500}
            invalid={Boolean(errors.load)}
            aria-describedby={describedBy('load', { error: errors.load?.message })}
            {...register('load', { valueAsNumber: true })}
          />
        </Field>
      </div>

      <Controller
        control={control}
        name="interval"
        render={({ field }) => (
          <SegmentedControl
            label="Check weather every"
            name="interval"
            options={INTERVAL_OPTIONS}
            value={field.value}
            onChange={field.onChange}
          />
        )}
      />

      <Button type="submit" loading={isPlanning}>
        {isPlanning ? 'Checking routes…' : 'Find routes'}
      </Button>
    </form>
  )
}
