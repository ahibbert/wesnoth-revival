// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once

#include <atomic>
#include <cstdint>

namespace revival_lifecycle {
struct snapshot {
	std::uint64_t generation;
	bool background;
};

class state {
public:
	snapshot get() const
	{
		const auto value = value_.load(std::memory_order_acquire);
		return {value >> 1, (value & 1) != 0};
	}

	bool is_current_background(snapshot candidate) const
	{
		const auto value = value_.load(std::memory_order_acquire);
		return candidate.background && (value & 1) != 0 && (value >> 1) == candidate.generation;
	}

	void will_background()
	{
		auto old = value_.load(std::memory_order_relaxed);
		while((old & 1) == 0) {
			const auto next = (((old >> 1) + 1) << 1) | 1;
			if(value_.compare_exchange_weak(old, next, std::memory_order_release, std::memory_order_relaxed)) return;
		}
	 }

	void foreground()
	{
		auto old = value_.load(std::memory_order_relaxed);
		while(old & 1) {
			const auto next = ((old >> 1) + 1) << 1;
			if(value_.compare_exchange_weak(old, next, std::memory_order_release, std::memory_order_relaxed)) return;
		}
	 }
private:
	std::atomic<std::uint64_t> value_{0};
};

class session_cursor {
public:
	void reset()
	{
		armed_ = false;
		generation_ = 0;
	}

	bool observe(snapshot current, bool eligible)
	{
		if(!armed_) {
			if(!eligible) return false;
			armed_ = true;
			generation_ = current.generation;
			return false;
		}

		if(!eligible) {
			generation_ = current.generation;
			return false;
		}

		if(current.generation <= generation_) return false;
		generation_ = current.generation;
		return current.background;
	}

private:
	std::uint64_t generation_ = 0;
	bool armed_ = false;
};
} // namespace revival_lifecycle
